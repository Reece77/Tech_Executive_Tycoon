"""The conversations' monthly cap, reserved before each call (M57r-B, review 10 item 22).

Before an LLM call a conversation reserves the call's bounded cost (its prompt at one token a
character, and the adapter's most output tokens) against the save folder's cap for the
calendar month, atomically across threads and processes (the API, the CLI beside it, two
saves in one folder): the month's recorded spend plus every open reservation plus this one
must fit. The call is refused when it does not, so the cap is never overspent. Afterwards, in a
`finally`, the reservation is released and the call's actual cost recorded at once, whatever
happens to the save's transaction after it, in the reservation's month and exactly once
(M67r-B, `settle`).

A reservation a crashed process never released lapses after `STALE_S`, so a crash costs at
most a few minutes of the cap. Wall-clock time is fine here: none of this is the simulation.
"""

from __future__ import annotations

import json
import logging
import os
import secrets
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import IO, Any

from tst.llm.settings import add_spend, month_key, month_spend

log = logging.getLogger(__name__)

RESERVE_FILE = "llm_reservations.json"
LOCK_FILE = "llm_spend.lock"
STALE_S = 600.0  # tunable-exempt: a reservation older than this was left by a crash
DROP_S = 86_400.0  # tunable-exempt: ...and one older than a day is forgotten
MAX_OUTPUT_TOKENS = 1500  # tunable-exempt: the adapter's most output tokens a conversation call
MID_MONTH = 15  # tunable-exempt: calendar: a day inside any month
_thread_lock = threading.Lock()


@dataclass(frozen=True, slots=True)
class Reservation:
    id: str
    month: str
    cents: float


def _os_lock(handle: IO[bytes]) -> None:
    if sys.platform == "win32":
        import msvcrt

        handle.seek(0)
        for _ in range(600):  # tunable-exempt: up to a minute of other writers
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                return
            except OSError:
                time.sleep(0.1)
        raise OSError("the conversation budget is locked by another process")
    import fcntl

    fcntl.flock(handle.fileno(), fcntl.LOCK_EX)


def _os_unlock(handle: IO[bytes]) -> None:
    if sys.platform == "win32":
        import msvcrt

        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


@contextmanager
def folder_lock(save_dir: Path) -> Iterator[None]:
    """The save folder's budget lock: one holder across this process's threads and others."""
    save_dir.mkdir(parents=True, exist_ok=True)
    with _thread_lock, (save_dir / LOCK_FILE).open("a+b") as handle:
        _os_lock(handle)
        try:
            yield
        finally:
            _os_unlock(handle)


def _read(save_dir: Path) -> dict[str, Any]:
    """{month: {id: [cents, unix time]}, SETTLING: {...}}"""
    try:
        raw = json.loads((save_dir / RESERVE_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}


def _write(save_dir: Path, data: dict[str, Any]) -> None:
    tmp = save_dir / f"{RESERVE_FILE}.{os.getpid()}.tmp"
    tmp.write_text(json.dumps(data, sort_keys=True), encoding="utf-8")
    tmp.replace(save_dir / RESERVE_FILE)


def outstanding(save_dir: Path, month: str | None = None) -> float:
    """Cents reserved this month by calls still running (stale ones aside)."""
    key = month or month_key()
    now = time.time()
    held = _read(save_dir).get(key, {})
    return float(sum(c for c, at in held.values() if now - at < STALE_S))


def reserve(save_dir: Path, cap_cents: float, cents: float) -> Reservation | None:
    """Reserve `cents` of this month's cap, or None when the spend, the open reservations and
    this one would pass it."""
    with folder_lock(save_dir):
        _recover(save_dir)
        key = month_key()
        data = _read(save_dir)
        now = time.time()
        # a stale reservation no longer counts against the cap, but is kept for a day so a
        # very slow call still settles (and a second settle finds it gone)
        held = {k: v for k, v in data.get(key, {}).items() if now - v[1] < DROP_S}
        spent = month_spend(save_dir).conversation_cents
        live = sum(c for c, at in held.values() if now - at < STALE_S)
        if spent + live + cents > cap_cents:
            return None
        rid = secrets.token_hex(8)
        held[rid] = [cents, now]
        kept = {SETTLING: data[SETTLING]} if SETTLING in data else {}
        _write(save_dir, {**kept, key: held})  # earlier months' reservations are over
        return Reservation(rid, key, cents)


# M67r-B (review 11 item 16): settling moves a reservation to a charge in one write of this
# file, then the charge is added to the month's spend, then dropped from here. A process that
# stops between those writes leaves the charge here, and the next holder of the folder lock
# finishes it exactly once: the entry keeps the month's conversation spend from before it, so
# a charge already added (the spend moved past it) is not added again. Every writer of the
# conversation spend holds the folder lock, so nothing else moves it meanwhile.
SETTLING = "settling"  # {id: [month, cents, calls, spend cents before, spend calls before]}


def _month_time(month: str) -> datetime:
    """A moment in the calendar month `month` ("YYYY-MM"), for add_spend's `now`."""
    return datetime.strptime(month, "%Y-%m").replace(tzinfo=UTC, day=MID_MONTH)


def _finish(save_dir: Path, data: dict[str, Any], rid: str) -> None:
    month, cents, calls, before_cents, before_calls = data[SETTLING][rid]
    now = _month_time(month)
    spend = month_spend(save_dir, now)
    if (spend.conversation_cents, spend.conversation_calls) == (before_cents, before_calls):
        add_spend(save_dir, 0.0, conversation_cents=cents, conversation_calls=calls, now=now)
    del data[SETTLING][rid]
    if not data[SETTLING]:
        del data[SETTLING]
    _write(save_dir, data)


def _recover(save_dir: Path) -> None:
    """Finish any charge a stopped process left half settled (the caller holds the lock)."""
    data: dict[str, Any] = _read(save_dir)
    for rid in sorted(data.get(SETTLING, {})):
        _finish(save_dir, data, rid)


def settle(save_dir: Path, reservation: Reservation, actual_cents: float, calls: int) -> None:
    """Release the reservation and record what the call cost, in the reservation's month,
    exactly once (a second call for the same reservation changes nothing)."""
    with folder_lock(save_dir):
        _recover(save_dir)
        data: dict[str, Any] = _read(save_dir)
        held = data.get(reservation.month, {})
        if reservation.id not in held:
            return  # already settled (or lapsed and settled by a retry): nothing to add
        del held[reservation.id]
        if not actual_cents and not calls:
            _write(save_dir, data)
            return
        before = month_spend(save_dir, _month_time(reservation.month))
        data.setdefault(SETTLING, {})[reservation.id] = [
            reservation.month,
            actual_cents,
            calls,
            before.conversation_cents,
            before.conversation_calls,
        ]
        _write(save_dir, data)  # the commit point: the charge can no longer be lost
        _finish(save_dir, data, reservation.id)


def locked_add_spend(save_dir: Path, cents: float, **counts: Any) -> None:
    """sim-core's `add_spend` under the folder lock (review 11 item 16): its own lock is a
    thread lock, so a CLI advance beside the API could lose a write."""
    with folder_lock(save_dir):
        add_spend(save_dir, cents, **counts)
