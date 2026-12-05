"""The yearly review (docs/formulas.md 67.3): each January a strategic rival scores its year
(growth, its core category's share) and may switch strategy.

Randomness: stream `strategy`, key `(0, year, *rival key)`: the switch draw, then (on a switch)
the next archetype's draw, by company id. Nothing is announced: a switch shows only in the
moves that follow."""

from __future__ import annotations

from dataclasses import replace

from tst.sim.calendar import MONTHS_PER_YEAR
from tst.sim.data_models import Balance, GameData
from tst.sim.press.names import rival_ceo_id
from tst.sim.rivals.models import stream_key
from tst.sim.rivals.setup import main_category
from tst.sim.rivals.strategy.archetypes import archetype_key, first_turn, stored
from tst.sim.rivals.strategy.config import ARCHETYPES
from tst.sim.rivals.strategy.market import category_share
from tst.sim.rivals.strategy.models import RivalStrategy
from tst.sim.rng import RngFactory
from tst.sim.state import CompanyState, GameState

REVIEW_FAMILY = 0  # tunable-exempt: stream strategy's key family of the yearly review
CALENDAR_START = 2010  # tunable-exempt: turn 0's year (the review key's year)


def year_of(turn: int) -> int:
    return CALENDAR_START + turn // MONTHS_PER_YEAR


def growth(company: CompanyState) -> float | None:
    """MRR now over MRR twelve months ago, less 1 (14.3's history); None without a year."""
    history = company.mrr_history
    if len(history) <= MONTHS_PER_YEAR or history[-1 - MONTHS_PER_YEAR] <= 0:
        return None
    # money-exact: ratio: a growth rate between two revenues
    return history[-1] / history[-1 - MONTHS_PER_YEAR] - 1


def switch_chance(bad_years: int, new_ceo: bool, fit: float, balance: Balance) -> float:
    """p = switch_base + two_bad_years [2+ bad years] + new_ceo + misfit x (1 - fit), at most 1;
    `fit` is the current archetype's affinity for the leader's personality over the best."""
    rb = balance.strategy.review
    p = rb.switch_base + rb.misfit * (1 - fit)
    if bad_years >= 2:  # tunable-exempt: "two bad years" (67.3)
        p += rb.two_bad_years
    if new_ceo:
        p += rb.new_ceo
    return min(1.0, p)


def next_archetype(current: str, weights: dict[str, float], u: float) -> str:
    """The next archetype by the leader's affinity, without the current one, in ARCHETYPES
    order; `u` uniform in [0, 1)."""
    keys = [a for a in ARCHETYPES if a != current and weights.get(a, 0.0) > 0]
    if not keys:
        return current
    total = sum(weights[a] for a in keys)
    point, run = u * total, 0.0
    for a in keys:
        run += weights[a]
        if point < run:
            return a
    return keys[-1]


def review_one(
    state: GameState,
    company: CompanyState,
    rng: RngFactory,
    balance: Balance,
    data: GameData,
) -> RivalStrategy | None:
    """The company's record after this January's review (None: not reviewed)."""
    assert data.rivals is not None
    current = archetype_key(state, company, data)
    if current is None or company.personality is None:
        return None
    rb = balance.strategy.review
    record = stored(state, company.id) or RivalStrategy(
        company.id, current, since_turn=first_turn(state, balance)
    )
    core = main_category(state, company.id)
    share = category_share(state, company.id, core) if core is not None else None
    ceo = rival_ceo_id(state, company.id)
    first = record.reviewed_turn is None
    g = growth(company)
    lost = record.share is not None and share is not None and record.share - share > rb.bad_share
    bad = (g is not None and g < rb.bad_growth) or lost
    bad_years = record.bad_years + 1 if bad and not first else 0
    new_ceo = not first and ceo is not None and record.ceo_id is not None and ceo != record.ceo_id
    record = replace(record, bad_years=bad_years, reviewed_turn=state.turn, share=share, ceo_id=ceo)
    if state.turn - record.since_turn < rb.min_years * MONTHS_PER_YEAR:
        return record
    weights: dict[str, float] = {
        str(k): float(v) for k, v in data.rivals.affinity[company.personality].items()
    }
    fit = weights.get(current, 0.0) / max(weights.values())
    key = stream_key(company.id, company.rival_key)
    gen = rng.stream(state.turn, "strategy_review", REVIEW_FAMILY, year_of(state.turn), *key)
    if float(gen.random()) >= switch_chance(bad_years, new_ceo, fit, balance):
        return record
    chosen = next_archetype(current, weights, float(gen.random()))
    return replace(record, archetype=chosen, since_turn=state.turn, bad_years=0)


def yearly_review(
    state: GameState,
    rng: RngFactory,
    balance: Balance,
    data: GameData,
    strategic: tuple[CompanyState, ...],
) -> GameState:
    """Phase 2, each January after 67 began: every strategic rival's review, by company id."""
    if data.rivals is None or state.turn % MONTHS_PER_YEAR != 0:
        return state
    if state.turn <= first_turn(state, balance):
        return state
    changed = {}
    for company in strategic:
        record = review_one(state, company, rng, balance, data)
        if record is not None:
            changed[company.id] = record
    if not changed:
        return state
    keep = [s for s in state.rival_strategy.strategies if s.company_id not in changed]
    records = tuple(sorted((*keep, *changed.values()), key=lambda s: s.company_id))
    return state.evolve(rival_strategy=replace(state.rival_strategy, strategies=records))
