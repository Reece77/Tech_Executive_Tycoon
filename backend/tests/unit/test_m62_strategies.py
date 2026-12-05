"""M62 sub-task 2 (docs/formulas.md 67.1-67.3): strategies as lever weights and the yearly
review. History before strategy.from_turn is 41.8 target 1's fingerprint (test_m28_history)."""

from __future__ import annotations

from dataclasses import replace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tests.helpers import fresh_game
from tst.loader import LoadedData
from tst.sim.modes.models import GameMode
from tst.sim.rivals.decisions import candidates, reposition
from tst.sim.rivals.strategy.archetypes import (
    action_weight,
    active,
    archetype_key,
    levers,
    poach_appetite,
)
from tst.sim.rivals.strategy.config import ARCHETYPES
from tst.sim.rivals.strategy.models import RivalStrategy, StrategyState
from tst.sim.rivals.strategy.review import (
    next_archetype,
    review_one,
    switch_chance,
    yearly_review,
)
from tst.sim.rng import RngFactory
from tst.sim.state import CompanyState, GameState, with_company

JAN_2026 = 192
JAN_2027 = 204


def _co(state: GameState, name: str) -> CompanyState:
    return next(c for c in state.companies if c.name == name)


def test_real_companies_open_with_their_2010_strategies(loaded: LoadedData) -> None:
    state = fresh_game(loaded)
    data = loaded.game_data
    assert archetype_key(state, _co(state, "Apple"), data) == "premium_innovator"
    assert archetype_key(state, _co(state, "Dell"), data) == "cost_leader"
    assert archetype_key(state, _co(state, "Oracle"), data) == "consolidator"
    # by personality where rivals.yaml names no strategy: Zoho is a cost_leader personality
    assert archetype_key(state, _co(state, "Zoho"), data) == "cost_leader"
    assert archetype_key(state, state.player, data) is None


def test_every_rival_with_a_personality_has_a_known_archetype(loaded: LoadedData) -> None:
    state = fresh_game(loaded)
    keys = {archetype_key(state, c, loaded.game_data) for c in state.rivals() if c.personality}
    assert keys <= set(ARCHETYPES) and len(keys) == len(ARCHETYPES)


def test_a_kept_brand_holds_no_strategy(loaded: LoadedData) -> None:
    state = fresh_game(loaded)
    brand = replace(_co(state, "Zoho"), parent_id=state.player.id)
    assert archetype_key(with_company(state, brand), brand, loaded.game_data) is None


def test_levers_act_only_from_2026_or_with_hard_rivals(loaded: LoadedData) -> None:
    b, data = loaded.balance, loaded.game_data
    state = fresh_game(loaded)
    dell = _co(state, "Dell")
    assert b.strategy.from_turn == JAN_2026
    assert levers(state, dell, b, data) is None
    assert poach_appetite(state, dell, b, data) == 1.0
    later = state.evolve(turn=JAN_2026)
    assert active(later, b)
    arch = levers(later, dell, b, data)
    assert arch is not None and arch.price_factor < 1
    hard = state.evolve(mode=GameMode(kind="campaign", challenges=("hard_rivals",)))
    assert levers(hard, dell, b, data) == arch


def test_action_weights_read_the_named_levers(loaded: LoadedData) -> None:
    assert loaded.game_data.rivals is not None
    a = loaded.game_data.rivals.archetype("fast_follower")
    assert action_weight(a, "enter_segment") == action_weight(a, "enter_region") == a.entry
    assert action_weight(a, "brand_push") == a.marketing
    assert action_weight(a, "poach") == a.poach_appetite
    assert action_weight(a, "price_cut") == a.actions["price_cut"]
    assert action_weight(a, "cut_costs") == 1.0  # not listed: unchanged


@pytest.mark.parametrize(
    ("ratio", "cut", "rise"),
    [(1.0, 0.0, 0.0), (1.4, 1.0, 0.0), (1.25, 0.5, 0.0), (0.75, 0.0, 0.5), (0.5, 0.0, 1.0)],
)
def test_prices_steer_toward_the_target(
    loaded: LoadedData, ratio: float, cut: float, rise: float
) -> None:
    """67.2 with band 0.10 and span 0.30: (r - 1.1) / 0.3 and (0.9 - r) / 0.3, clamped."""
    got = reposition(0.0, 0.0, ratio, False, loaded.balance)
    assert got == pytest.approx((cut, rise))


def test_no_rise_in_a_price_war_and_a_higher_need_stands(loaded: LoadedData) -> None:
    assert reposition(0.0, 0.0, 0.5, True, loaded.balance) == (0.0, 0.0)
    assert reposition(0.9, 0.2, 1.0, False, loaded.balance) == (0.9, 0.2)


def test_a_cost_leader_at_the_reference_price_wants_a_cut_from_2026(loaded: LoadedData) -> None:
    b, data = loaded.balance, loaded.game_data
    state = fresh_game(loaded)
    dell = _co(state, "Dell")
    balances: dict[tuple[int, str, str], int] = {}

    def cut_need(s: GameState) -> float:
        out = candidates(s, dell, balances, b, data)
        return max((c.need for c in out if c.action == "price_cut"), default=0.0)

    later = state.evolve(turn=JAN_2026)
    assert cut_need(later) > cut_need(state)


# --- The yearly review (67.3) ------------------------------------------------------------------


def test_the_switch_chance(loaded: LoadedData) -> None:
    b = loaded.balance
    r = b.strategy.review
    assert switch_chance(0, False, 1.0, b) == pytest.approx(r.switch_base)
    assert switch_chance(1, False, 1.0, b) == pytest.approx(r.switch_base)
    assert switch_chance(2, False, 1.0, b) == pytest.approx(r.switch_base + r.two_bad_years)
    assert switch_chance(0, True, 0.0, b) == pytest.approx(r.switch_base + r.new_ceo + r.misfit)


def test_the_next_archetype_follows_affinity_and_never_repeats() -> None:
    weights = {"cost_leader": 4.0, "harvester": 2.0, "consolidator": 2.0}
    assert next_archetype("cost_leader", weights, 0.0) == "consolidator"  # ARCHETYPES order
    assert next_archetype("cost_leader", weights, 0.99) == "harvester"
    assert next_archetype("cost_leader", {"cost_leader": 1.0}, 0.5) == "cost_leader"


@given(st.sampled_from(ARCHETYPES), st.floats(0, 0.999999))
def test_the_next_archetype_is_always_another_known_one(current: str, u: float) -> None:
    weights = dict.fromkeys(ARCHETYPES, 1.0)
    got = next_archetype(current, weights, u)
    assert got in ARCHETYPES and got != current


def _reviewable(loaded: LoadedData, record: RivalStrategy | None = None) -> GameState:
    state = fresh_game(loaded).evolve(turn=JAN_2027 + 36)
    if record is not None:
        state = state.evolve(rival_strategy=StrategyState(strategies=(record,)))
    return state


def test_no_review_before_a_year_of_strategies(loaded: LoadedData) -> None:
    b, data = loaded.balance, loaded.game_data
    state = fresh_game(loaded).evolve(turn=JAN_2026)
    dell = _co(state, "Dell")
    assert yearly_review(state, RngFactory(1), b, data, (dell,)) is state
    earlier = fresh_game(loaded).evolve(turn=JAN_2026 - 12)
    assert yearly_review(earlier, RngFactory(1), b, data, (dell,)) is earlier


def test_a_review_records_the_year_and_is_seeded(loaded: LoadedData) -> None:
    b, data = loaded.balance, loaded.game_data
    state = _reviewable(loaded)
    dell = _co(state, "Dell")
    one = review_one(state, dell, RngFactory(5), b, data)
    two = review_one(state, dell, RngFactory(5), b, data)
    assert one == two and one is not None
    assert one.reviewed_turn == state.turn and one.share is not None


def test_two_bad_years_and_a_certain_draw_switch_the_strategy(loaded: LoadedData) -> None:
    b, data = loaded.balance, loaded.game_data
    state = _reviewable(
        loaded,
        RivalStrategy(
            company_id=0, archetype="cost_leader", since_turn=JAN_2026, bad_years=1, share=1.0
        ),
    )
    dell = _co(state, "Dell")
    record = RivalStrategy(
        dell.id, "cost_leader", JAN_2026, bad_years=1, reviewed_turn=0, share=1.0
    )
    state = state.evolve(rival_strategy=StrategyState(strategies=(record,)))
    sure = b.model_copy(
        update={
            "strategy": b.strategy.model_copy(
                update={"review": b.strategy.review.model_copy(update={"two_bad_years": 1.0})}
            )
        }
    )
    got = review_one(state, dell, RngFactory(5), sure, data)
    assert got is not None and got.archetype != "cost_leader"
    assert (got.since_turn, got.bad_years) == (state.turn, 0)
    # within review.min_years of the last switch, never
    recent = replace(record, since_turn=state.turn - 12)
    state = state.evolve(rival_strategy=StrategyState(strategies=(recent,)))
    kept = review_one(state, dell, RngFactory(5), sure, data)
    assert kept is not None and kept.archetype == "cost_leader" and kept.bad_years == 2


def test_switches_are_rare_with_good_years(loaded: LoadedData) -> None:
    """With no bad years and no new leader, about switch_base + misfit a year switch."""
    b, data = loaded.balance, loaded.game_data
    state = _reviewable(loaded)
    rivals = [c for c in state.rivals() if archetype_key(state, c, data) is not None]
    switched = 0
    for seed in range(1, 6):
        after = yearly_review(state, RngFactory(seed), b, data, tuple(rivals))
        for s in after.rival_strategy.strategies:
            switched += s.since_turn == state.turn
    rate = switched / (5 * len(rivals))
    assert 0 < rate < 0.2
