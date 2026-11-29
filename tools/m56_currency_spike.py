"""M56 sub-task 1 (docs/tasks/M56-shared-core.md): do M54's currencies map onto sim-core 0.3's
currency-keyed balances without changing M30's state cache?

Runs today's engine (no tst/sim change) on M30's strategies and seeds and, after every month,
digests the state three ways:

- `today`: M30's own Digester, as the fixture was recorded;
- `simcore_raw`: the same values carried in sim-core's types (balances keyed (company,
  account, "USD"); the founder's personal book lines as `simcore.kernel.ledger.LedgerLine`
  with `division_id` in `dims`) with no mapping: shows the cut the brief predicted;
- `simcore_mapped`: those sim-core values read through the recorded form the PM ruling of
  2026-11-29 approves (a USD line with at most a `division_id` dimension as TST's old line;
  a (company, account, "USD") key as (company, account); anything else raises).

It also times TST's `apply_entries` against sim-core's (with TST's two-book chart) on every
month's posted entries. Throwaway: the real mapping lands in tst/balance/m30.py.

    cd backend && uv run python ../tools/m56_currency_spike.py --turns 24

It reads TST's pre-M56 ledger types, so it runs on `main` at 14d9565 (the reading recorded in
the brief), not after sub-task 4.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import sys
import time
from collections.abc import Mapping

from simcore.kernel import ledger as sc

from tst.balance import game as game_module
from tst.balance import m30
from tst.balance.game import start_game
from tst.balance.report import SCENARIO
from tst.sim import ledger as tst_ledger

CHART = sc.Chart(books=(sc.Book("company", ""), sc.Book("personal", "9", "person")))
LINE_LABEL = b"dc:tst.sim.ledger.LedgerLine"


def to_simcore_line(line: tst_ledger.LedgerLine) -> sc.LedgerLine:
    dims = () if line.division_id is None else (("division_id", line.division_id),)
    return sc.LedgerLine(line.account, line.amount, dims=dims)


def to_simcore_entry(e: tst_ledger.LedgerEntry) -> sc.LedgerEntry:
    return sc.LedgerEntry(e.turn, e.company_id, e.memo, tuple(map(to_simcore_line, e.lines)))


def to_simcore_state(state: object) -> object:
    """The state with every personal-book line in sim-core's type (the only ledger lines a
    GameState holds)."""
    book = tuple(
        dataclasses.replace(p, lines=tuple(map(to_simcore_line, p.lines)))
        for p in state.personal_book  # type: ignore[attr-defined]
    )
    return dataclasses.replace(state, personal_book=book)  # type: ignore[type-var]


def to_simcore_balances(b: Mapping[tuple[int, str], int]) -> dict[tuple[int, str, str], int]:
    return {(c, a, sc.DEFAULT_CURRENCY): v for (c, a), v in b.items()}


class RecordedForm(m30.Digester):
    """The approved mapping (PM ruling 2026-11-29, item 1), ledger half."""

    def _encode(self, value: object) -> bytes:
        if type(value) is sc.LedgerLine:
            if value.currency != sc.DEFAULT_CURRENCY:
                raise TypeError(f"no recorded form for a {value.currency} line")
            division: int | None = None
            if value.dims:
                if len(value.dims) != 1 or value.dims[0][0] != "division_id":
                    raise TypeError(f"no recorded form for dimensions {value.dims!r}")
                division = int(value.dims[0][1])
            parts = (self.digest(value.account), self.digest(value.amount), self.digest(division))
            return b"|".join((LINE_LABEL, *parts))
        return super()._encode(value)


def recorded_balances(b: Mapping[tuple[int, str, str], int]) -> dict[tuple[int, str], int]:
    out: dict[tuple[int, str], int] = {}
    for (company, account, currency), v in b.items():
        if currency != sc.DEFAULT_CURRENCY:
            raise TypeError(f"no recorded form for a {currency} balance")
        out[(company, account)] = v
    return out


def digest(d: m30.Digester, state: object, balances: object) -> str:
    s, b = d.digest(state), d.digest(balances)
    d.next_month()
    return hashlib.sha256(s + b).hexdigest()[: m30.HEX]


CAPTURED: list[tuple[dict[tuple[int, str], int], tuple[tst_ledger.LedgerEntry, ...]]] = []


def _capturing(balances, entries):  # type: ignore[no-untyped-def]
    entries = tuple(entries)
    CAPTURED.append((dict(balances), entries))
    return tst_ledger.apply_entries(balances, entries)


game_module.apply_entries = _capturing  # every posting the balance runner makes


def run(name: str, seed: int, turns: int) -> dict[str, object]:
    game = start_game(m30.loaded(), seed, SCENARIO)
    script = m30.strategy(name)
    want = m30.recorded()[m30.key(name, seed)]
    today, raw, mapped = m30.Digester(), m30.Digester(), RecordedForm()
    first = {"today": None, "simcore_raw": None, "simcore_mapped": None}
    personal_lines = divisions = 0
    t_tst = t_sc = 0.0
    month = 0
    while game.state.turn < turns and not game.state.ended:
        script(game)
        game.turn()
        state_sc = to_simcore_state(game.state)
        bal_sc = to_simcore_balances(game.balances)
        got = {
            "today": digest(today, game.state, game.balances),
            "simcore_raw": digest(raw, state_sc, bal_sc),
            "simcore_mapped": digest(mapped, state_sc, recorded_balances(bal_sc)),
        }
        for k, v in got.items():
            if first[k] is None and v != want[month]:
                first[k] = month
        personal_lines = sum(len(p.lines) for p in game.state.personal_book)
        for before, entries in CAPTURED:
            sc_entries = [to_simcore_entry(e) for e in entries]
            sc_before = to_simcore_balances(before)
            divisions += sum(1 for e in entries for ln in e.lines if ln.division_id is not None)
            t0 = time.perf_counter()
            mine = tst_ledger.apply_entries(before, entries)
            t1 = time.perf_counter()
            theirs = sc.apply_entries(sc_before, sc_entries, CHART)
            t2 = time.perf_counter()
            t_tst, t_sc = t_tst + t1 - t0, t_sc + t2 - t1
            assert recorded_balances(theirs) == mine, (name, seed, month)
        CAPTURED.clear()
        month += 1
    return {
        "run": m30.key(name, seed),
        "months": month,
        "first_mismatch": first,
        "personal_lines_at_end": personal_lines,
        "division_lines": divisions,
        "apply_ms_tst": round(t_tst * 1000, 1),
        "apply_ms_simcore": round(t_sc * 1000, 1),
    }


def raises_check() -> dict[str, bool]:
    d = RecordedForm()
    out = {}
    for label, line in (
        ("eur_line", sc.LedgerLine("1000_cash", 1, "EUR")),
        ("extra_dim", sc.LedgerLine("1000_cash", 1, dims=(("division_id", 1), ("region", 2)))),
        ("other_dim", sc.LedgerLine("1000_cash", 1, dims=(("region", 2),))),
    ):
        try:
            d.digest(line)
            out[label] = False
        except TypeError:
            out[label] = True
    try:
        recorded_balances({(1, "1000_cash", "EUR"): 1})
        out["eur_balance"] = False
    except TypeError:
        out["eur_balance"] = True
    return out


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--turns", type=int, default=24)
    args = p.parse_args()
    rows = [run(n, s, args.turns) for n, s in m30.jobs()]
    print(json.dumps({"rows": rows, "raises": raises_check()}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
