"""A rival's strategy and its levers (docs/formulas.md 67.1-67.2): which archetype a company
holds, whether 67 acts this month, and the weights the decision code reads.

Pure lookups; nothing here draws. The decision code (15.3, 21.6, 28.6) asks `levers` for a
rival's archetype and gets None before `strategy.from_turn` (67.8 target 0), for a company that
is not a strategic rival, and in a world without rivals.yaml: then it decides as it always has.
"""

from __future__ import annotations

from tst.sim.data_models import Balance, GameData
from tst.sim.modes.challenges import rules_of
from tst.sim.rivals.strategy.config import ArchetypeDef
from tst.sim.rivals.strategy.models import RivalStrategy
from tst.sim.state import CompanyState, GameState, derived

HARD_RIVALS = "hard_rivals"  # M51's challenge (63.2): 67 from the first month (67.9)


def hard_rivals(state: GameState) -> bool:
    return HARD_RIVALS in rules_of(state.mode)


def active(state: GameState, balance: Balance) -> bool:
    """67 acts this month: from strategy.from_turn, or from the first month with Hard rivals."""
    return state.turn >= balance.strategy.from_turn or hard_rivals(state)


def first_turn(state: GameState, balance: Balance) -> int:
    """The month 67 began acting in this game (for the review's first year)."""
    if hard_rivals(state):
        from tst.sim.modes.models import world_start_turn

        return world_start_turn(state.mode)
    return balance.strategy.from_turn


def reaction_mult(state: GameState, balance: Balance) -> float:
    """x every reaction's chance: strategy.hard_rivals_mult with Hard rivals (67.9), else 1."""
    return balance.strategy.hard_rivals_mult if hard_rivals(state) else 1.0


def eligible(company: CompanyState) -> bool:
    """A rival that can hold a strategy: in business, with a personality, not a kept brand or
    subsidiary (28.5: it decides by its parent's directive) and not a chain company (41.1)."""
    return (
        company.is_rival
        and company.alive
        and company.personality is not None
        and company.parent_id is None
        and not company.is_chain
    )


def stored(state: GameState, company_id: int) -> RivalStrategy | None:
    """The company's strategy record, if it has one (a founding by strategy or a switch)."""

    def index() -> dict[int, RivalStrategy]:
        return {s.company_id: s for s in state.rival_strategy.strategies}

    return derived(state, "rival_strategy_by_company", index).get(company_id)


def opening_key(company: CompanyState, data: GameData) -> str | None:
    """The company's 2010 strategy: rivals.yaml by name, else its personality's default."""
    if data.rivals is None or company.personality is None:
        return None
    named = data.rivals.companies.get(company.name)
    if named is not None:
        return named.strategy
    return data.rivals.default_by_personality.get(company.personality)


def archetype_key(state: GameState, company: CompanyState, data: GameData) -> str | None:
    """The archetype the company holds now (hidden: CLAUDE.md section 8), or None."""
    if data.rivals is None or not eligible(company):
        return None
    record = stored(state, company.id)
    return record.archetype if record is not None else opening_key(company, data)


def levers(
    state: GameState, company: CompanyState, balance: Balance, data: GameData
) -> ArchetypeDef | None:
    """The archetype whose levers act on the company this month (67.1), or None."""
    if not active(state, balance):
        return None
    key = archetype_key(state, company, data)
    if key is None or data.rivals is None:
        return None
    return data.rivals.archetype(key)


def action_weight(arch: ArchetypeDef, action: str) -> float:
    """The archetype's multiplier on a 15.3 action's personality weight (67.1)."""
    if action in ("enter_segment", "enter_region"):
        return arch.entry
    if action == "brand_push":
        return arch.marketing
    if action == "poach":
        return arch.poach_appetite
    return arch.action(action)


def poach_appetite(
    state: GameState, company: CompanyState, balance: Balance, data: GameData
) -> float:
    """The rival's appetite for poaching (67.4), x on its poach weight; M63 reads it for whom
    a rival targets. 1 where 67 does not act."""
    arch = levers(state, company, balance, data)
    return 1.0 if arch is None else arch.poach_appetite
