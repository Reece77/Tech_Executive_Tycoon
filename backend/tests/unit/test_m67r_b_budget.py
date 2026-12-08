"""M67r-B (review 11 item 16): the conversation budget never loses or misdates a charge. A
call reserved in November and settled in December is charged to November; a process that
stops between the reservation's release and the charge leaves it to the next holder of the
folder lock, which adds it exactly once; settling twice charges once; every spend write
holds the folder lock; the conversation's output bound is sim-core's."""

from __future__ import annotations

import multiprocessing
from datetime import UTC, datetime
from pathlib import Path

import pytest

from tst.conversations import budget
from tst.llm.settings import add_spend, month_key, month_spend

NOV = datetime(2026, 11, 20, tzinfo=UTC)
DEC = datetime(2026, 12, 3, tzinfo=UTC)


def _reserve_in(
    month: datetime, tmp_path: Path, cents: float, monkeypatch: pytest.MonkeyPatch
) -> budget.Reservation:
    monkeypatch.setattr(budget, "month_key", lambda now=None: month_key(now or month))
    held = budget.reserve(tmp_path, 1000.0, cents)
    assert held is not None
    return held


def test_a_charge_goes_to_the_reservations_month(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review 11 C08: reserved in November, settled in December, it recorded 0 for November
    and 9 cents for December."""
    held = _reserve_in(NOV, tmp_path, 10.0, monkeypatch)
    monkeypatch.setattr(budget, "month_key", lambda now=None: month_key(now or DEC))
    budget.settle(tmp_path, held, 9.0, 1)
    assert month_spend(tmp_path, NOV).conversation_cents == pytest.approx(9.0)
    assert month_spend(tmp_path, NOV).conversation_calls == 1
    assert month_spend(tmp_path, DEC).conversation_cents == 0.0


def test_settling_twice_charges_once(tmp_path: Path) -> None:
    held = budget.reserve(tmp_path, 100.0, 5.0)
    assert held is not None
    budget.settle(tmp_path, held, 3.0, 1)
    budget.settle(tmp_path, held, 3.0, 1)
    assert month_spend(tmp_path).conversation_cents == pytest.approx(3.0)
    assert month_spend(tmp_path).conversation_calls == 1


@pytest.mark.parametrize("stop_after", ["commit", "charge"])
def test_a_stop_mid_settlement_loses_nothing_and_adds_nothing_twice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stop_after: str
) -> None:
    """Review 11 C08: the reservation was released before the charge was recorded, so a
    process exit between them lost both. Now the charge is written with the release; a stop
    after it (before or after the spend file moved) is finished by the next lock holder."""
    held = budget.reserve(tmp_path, 100.0, 5.0)
    assert held is not None

    class Stop(Exception):
        pass

    real_add = budget.add_spend

    def stop_before_charge(*args: object, **kwargs: object) -> None:
        raise Stop

    def stop_after_charge(*args: object, **kwargs: object) -> None:
        real_add(*args, **kwargs)  # type: ignore[arg-type]
        raise Stop

    monkeypatch.setattr(
        budget, "add_spend", stop_before_charge if stop_after == "commit" else stop_after_charge
    )
    with pytest.raises(Stop):
        budget.settle(tmp_path, held, 4.0, 1)
    monkeypatch.setattr(budget, "add_spend", real_add)
    assert budget.outstanding(tmp_path) == 0.0  # released either way
    budget.reserve(tmp_path, 100.0, 1.0)  # the next holder of the lock finishes it
    assert month_spend(tmp_path).conversation_cents == pytest.approx(4.0)
    assert month_spend(tmp_path).conversation_calls == 1
    budget.reserve(tmp_path, 100.0, 1.0)
    assert month_spend(tmp_path).conversation_cents == pytest.approx(4.0)


def _spend(folder: str, n: int) -> None:
    for _ in range(n):
        budget.locked_add_spend(Path(folder), 1.0, calls=1)


def test_spend_writes_from_two_processes_lose_nothing(tmp_path: Path) -> None:
    """Review 11 F41: sim-core's add_spend holds a thread lock only, so a CLI advance beside
    the API could lose a write. Every TST writer goes through the folder lock."""
    ctx = multiprocessing.get_context("spawn")
    procs = [ctx.Process(target=_spend, args=(str(tmp_path), 40)) for _ in range(3)]
    for p in procs:
        p.start()
    for p in procs:
        p.join(120)
        assert p.exitcode == 0
    assert month_spend(tmp_path).calls == 120


def test_every_spend_writer_holds_the_folder_lock() -> None:
    """No TST module calls sim-core's add_spend outside the budget's lock."""
    import re

    root = Path(__file__).resolve().parents[2] / "tst"
    for path in root.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        calls = re.findall(r"(?<![\w.])add_spend\(", text)
        if path.name == "budget.py":
            continue
        assert not calls, f"{path} calls add_spend without the folder lock"


def test_the_output_bound_is_sim_cores() -> None:
    """Review 11 F41: `MAX_OUTPUT_TOKENS` must equal sim-core's TEXT_MAX_TOKENS."""
    from simcore_llm.anthropic_adapter import TEXT_MAX_TOKENS

    assert budget.MAX_OUTPUT_TOKENS == TEXT_MAX_TOKENS


def test_add_spend_alone_still_counts(tmp_path: Path) -> None:
    add_spend(tmp_path, 0.0, conversation_cents=2.0, conversation_calls=1)
    assert month_spend(tmp_path).conversation_cents == 2.0
