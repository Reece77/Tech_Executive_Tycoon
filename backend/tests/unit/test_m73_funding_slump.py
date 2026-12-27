"""M73 (formulas.md 15.4, 60.3 target 2): in a funding slump a rival startup's chance to close a
round falls beyond the climate itself; in ordinary months it is 15.4's chance unchanged."""

from __future__ import annotations

import pytest

from tst.balance import m50
from tst.loader import LoadedData
from tst.sim.calendar import ym_to_turn
from tst.sim.finance.fundraising import climate
from tst.sim.ledger import CASH
from tst.sim.rivals.startups import found_startups, startup_funding
from tst.sim.rng import RngFactory
from tst.sim.state import CompanyState, GameState

COST = 10_000_000  # $100,000 a month


def _startup(loaded: LoadedData, year: int, month: int) -> tuple[GameState, CompanyState]:
    """A 2008 game's state in the month, with a startup founded for certain (found_rate 1)."""
    rv = loaded.balance.rivals
    eager = rv.model_copy(update={"startup": rv.startup.model_copy(update={"found_rate": 1.0})})
    balance = loaded.balance.model_copy(update={"rivals": eager})
    state = m50.start(1, 2008).state
    state, _, _ = found_startups(state, RngFactory(1), balance, loaded.game_data)
    company = next(c for c in state.companies if c.is_startup)
    return state.evolve(turn=ym_to_turn(year, month)), company


def _closes(loaded: LoadedData, year: int, month: int, draw: float) -> bool:
    state, company = _startup(loaded, year, month)
    b, d = loaded.balance, loaded.game_data
    _, entries, move, failed = startup_funding(state, company, draw, 1.0, COST, b, d)
    assert failed is (move is None) and len(entries) == (move is not None)
    for entry in entries:  # balanced, and cash in is the round
        assert sum(x.amount for x in entry.lines) == 0
        assert sum(x.amount for x in entry.lines if x.account == CASH) == round(
            COST * b.rivals.startup.raise_months
        )
    return move is not None


@pytest.mark.parametrize(
    ("year", "month", "slump"),
    [(2008, 9, False), (2008, 10, True), (2009, 3, True), (2009, 9, True), (2009, 10, False)],
)
def test_a_slump_cuts_the_chance_beyond_the_climate(
    loaded: LoadedData, year: int, month: int, slump: bool
) -> None:
    sb = loaded.balance.rivals.startup
    state, _ = _startup(loaded, year, month)
    v = climate(state, loaded.game_data)
    assert (v < sb.slump_climate) is slump
    chance = sb.raise_chance * v * (sb.slump_chance if slump else 1.0)
    assert _closes(loaded, year, month, chance * 0.999)
    assert not _closes(loaded, year, month, chance * 1.001)


def test_no_month_from_2010_to_2025_is_a_slump(loaded: LoadedData) -> None:
    """A 2010 game's history is untouched: only a later downturn can be a slump."""
    state = m50.start(1, 2010).state
    slump = loaded.balance.rivals.startup.slump_climate
    turns = range(ym_to_turn(2010, 1), ym_to_turn(2025, 12) + 1)
    assert all(climate(state.evolve(turn=t), loaded.game_data) >= slump for t in turns)
