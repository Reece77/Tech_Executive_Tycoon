"""M67r-A sub-task 5 (review 11 #24-26): guards that regained their reach after M56.

- M30's digest rejects a `CoreState.meta` that disagrees with `save_meta` (C07), and reads
  sim-core's types with `isinstance` (a subclassed line is not digested as TST's);
- TST's ledger rejects a non-USD line or an unknown dimension when the entry is made (F31);
- the money guard treats `dmath.*` (any float-returning sim-core function) as float (F16);
- the purity scanner's new bans are in tests/unit/test_sim_purity.py."""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest
from simcore.kernel.ledger import LedgerLine

from tests.helpers import fresh_game
from tests.money_guard import scan
from tst.balance import m30
from tst.loader import LoadedData
from tst.sim.errors import UnbalancedEntryError
from tst.sim.ledger import CASH, COMMON_EQUITY, LedgerEntry, ledger_line


def test_a_meta_that_disagrees_with_save_meta_has_no_digest(loaded: LoadedData) -> None:
    """C07: meta.master_seed 7 -> 8 with save_meta fixed gave two states one digest."""
    state = fresh_game(loaded)
    m30.Digester().digest(state)  # the agreeing state digests
    wrong = dataclasses.replace(state.meta, master_seed=state.meta.master_seed + 1)
    other = dataclasses.replace(state, meta=wrong)
    assert other != state
    with pytest.raises(m30.RecordedFormError, match="meta"):
        m30.Digester().digest(other)


def test_a_subclassed_line_is_read_by_isinstance() -> None:
    """F31: `type(value) is LedgerLine` let a subclass in EUR digest without raising."""

    @dataclasses.dataclass(frozen=True, slots=True)
    class Sub(LedgerLine):
        pass

    with pytest.raises(m30.RecordedFormError):
        m30.Digester().digest(Sub(CASH, 1, "EUR"))
    usd = Sub(CASH, 1)
    assert m30.Digester().digest(usd) == m30.Digester().digest(ledger_line(CASH, 1))


@pytest.mark.parametrize(
    "lines",
    [
        (LedgerLine(CASH, 5, "EUR"), LedgerLine(COMMON_EQUITY, -5, "EUR")),
        (LedgerLine(CASH, 5, dims=(("region", 2),)), LedgerLine(COMMON_EQUITY, -5)),
        (
            LedgerLine(CASH, 5, dims=(("division_id", 1), ("region", 2))),
            LedgerLine(COMMON_EQUITY, -5),
        ),
        (LedgerLine(CASH, 5, dims=(("division_id", "1"),)), LedgerLine(COMMON_EQUITY, -5)),
    ],
)
def test_the_ledger_refuses_a_line_it_cannot_save(lines: tuple[LedgerLine, ...]) -> None:
    with pytest.raises(UnbalancedEntryError):
        LedgerEntry(0, 1, "x", lines)
    with pytest.raises(UnbalancedEntryError):
        LedgerEntry.transfer(
            turn=0,
            entity_id=1,
            memo="x",
            debit=CASH,
            credit=COMMON_EQUITY,
            amount=5,
            currency="EUR",
        )


def test_the_ledger_takes_a_usd_line_with_a_division() -> None:
    entry = LedgerEntry(0, 1, "x", (ledger_line(CASH, 5, 3), ledger_line(COMMON_EQUITY, -5)))
    assert entry.lines[0].dims == (("division_id", 3),)


def test_the_money_guard_flags_a_planted_dmath_product(tmp_path: Path) -> None:
    """F16: `revenue_cents * dmath.exp(-k)` was not flagged once dmath left tst/sim."""
    planted = tmp_path / "planted.py"
    planted.write_text(
        "from simcore.kernel import dmath\n\n\n"
        "def decayed(revenue_cents: int, k: float) -> int:\n"
        "    return round(revenue_cents * dmath.exp(-k))\n"
        "\n\n"
        "def logged(cost_cents: int) -> float:\n"
        "    return cost_cents * dmath.log(2.0)\n",
        encoding="utf-8",
    )
    hits = scan(tmp_path)
    assert [h.line for h in hits] == [5, 9], hits
