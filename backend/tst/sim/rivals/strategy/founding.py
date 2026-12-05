"""Rival founding by strategy (docs/formulas.md 67.7): from strategy.from_turn, 15.4's founding
chance of a category is weighed by what is happening in it, and the startup founded there holds
the strategy its gap calls for. Nothing here draws: 15.4's draws stand as they were."""

from __future__ import annotations

from dataclasses import dataclass, replace

from tst.sim.data_models import Balance, GameData
from tst.sim.rivals.strategy.archetypes import active
from tst.sim.rivals.strategy.market import breakouts
from tst.sim.rivals.strategy.models import RivalStrategy
from tst.sim.state import GameState, derived

EMPTY, HOT = "premium_innovator", "fast_follower"  # 67.7: the strategy each gap draws


@dataclass(frozen=True, slots=True)
class Climate:
    """One category's founding weight this month (67.7)."""

    mult: float = 1.0
    empty: bool = False
    archetype: str | None = None  # the strategy a startup founded here holds


def last_launches(state: GameState) -> dict[str, int]:
    """The latest launch month of a rival product in each category."""

    def index() -> dict[str, int]:
        player = {c.id for c in state.companies if c.is_player}
        out: dict[str, int] = {}
        for p in state.products:
            if p.launched_turn is None or p.company_id in player:
                continue
            out[p.category] = max(out.get(p.category, p.launched_turn), p.launched_turn)
        return out

    return derived(state, "strategy_last_launches", index)


def _startup_categories(state: GameState) -> set[str]:
    alive = {c.id for c in state.companies if c.is_startup and c.failed_turn is None}
    return {p.category for p in state.products if p.company_id in alive and p.status != "retired"}


def climates(state: GameState, balance: Balance, data: GameData) -> dict[str, Climate]:
    """Each category's climate this month; empty before 67 acts (15.4 unchanged)."""
    if not active(state, balance) or data.rivals is None:
        return {}
    fb = balance.strategy.founding
    last = last_launches(state)
    hot = {b.category for b in breakouts(state, balance)}
    crowded = _startup_categories(state)
    out: dict[str, Climate] = {}
    for category in data.categories:
        key = category.key
        seen = last.get(key)
        mult, empty, archetype = 1.0, False, None
        if seen is None or state.turn - seen >= fb.empty_months:
            mult, empty, archetype = fb.empty_mult, True, EMPTY
        elif key in hot:
            mult, archetype = fb.hot_mult, HOT
        if key in crowded:
            mult *= fb.crowded_mult
        out[key] = Climate(mult, empty, archetype)
    return out


def order(indices: list[int], keys: list[str], climate: dict[str, Climate]) -> list[int]:
    """Empty categories first, then the rest, each in categories.yaml order (67.7)."""
    first = [i for i in indices if climate.get(keys[i], Climate()).empty]
    return [*first, *(i for i in indices if i not in first)]


def founded_as(state: GameState, company_id: int, climate: Climate | None) -> GameState:
    """Record the founded startup's strategy where its category's gap names one."""
    if climate is None or climate.archetype is None:
        return state
    st = state.rival_strategy
    record = RivalStrategy(company_id, climate.archetype, since_turn=state.turn)
    records = tuple(sorted((*st.strategies, record), key=lambda s: s.company_id))
    return state.evolve(rival_strategy=replace(st, strategies=records))
