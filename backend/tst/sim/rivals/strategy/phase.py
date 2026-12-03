"""M62's monthly steps (docs/formulas.md 67), called from phase 2 around 15.3's decisions:
deals signed this month move relations (67.5); each January the relations decay and, once 67
acts, every strategic rival is reviewed (67.3); every month old price wars and copies are
pruned."""

from __future__ import annotations

from tst.sim.calendar import MONTHS_PER_YEAR
from tst.sim.data_models import Balance, GameData
from tst.sim.rivals.strategy.archetypes import active, eligible
from tst.sim.rivals.strategy.ledger import decay_year, observe_deals, prune
from tst.sim.rivals.strategy.review import yearly_review
from tst.sim.rng import RngFactory
from tst.sim.state import CompanyState, GameState


def strategic_rivals(
    state: GameState, balance: Balance, data: GameData
) -> tuple[CompanyState, ...]:
    """Rivals that hold a strategy and decide this month (67): eligible and not held to
    history by their own system, by company id."""
    from tst.sim.rivals.decisions import held

    return tuple(c for c in state.rivals() if eligible(c) and not held(state, c, balance, data))


def strategy_month_start(
    state: GameState, rng: RngFactory, balance: Balance, data: GameData
) -> GameState:
    """Phase 2, before the rivals decide."""
    state = observe_deals(state, balance)  # 67.5: deals signed this month
    if state.turn % MONTHS_PER_YEAR == 0:
        state = decay_year(state, balance)
        if active(state, balance) and data.rivals is not None:
            state = yearly_review(state, rng, balance, data, strategic_rivals(state, balance, data))
    return prune(state, balance)
