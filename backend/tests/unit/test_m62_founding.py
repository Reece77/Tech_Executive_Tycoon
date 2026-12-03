"""M62 sub-task 5 (docs/formulas.md 67.7): rival founding by strategy."""

from __future__ import annotations

from tests.helpers import fresh_game
from tst.loader import LoadedData
from tst.sim.rivals.startups import alive_startups, found_startups
from tst.sim.rivals.strategy.archetypes import archetype_key
from tst.sim.rivals.strategy.founding import (
    EMPTY,
    Climate,
    climates,
    founded_as,
    last_launches,
    order,
)
from tst.sim.rng import RngFactory

JAN_2026 = 192


def test_no_climate_before_2026(loaded: LoadedData) -> None:
    state = fresh_game(loaded)
    assert climates(state, loaded.balance, loaded.game_data) == {}


def test_a_category_without_launches_is_empty_and_draws_premium_innovators(
    loaded: LoadedData,
) -> None:
    b, data = loaded.balance, loaded.game_data
    state = fresh_game(loaded).evolve(turn=JAN_2026)
    weather = climates(state, b, data)
    last = last_launches(state)
    fb = b.strategy.founding
    for key, c in weather.items():
        seen = last.get(key)
        assert c.empty == (seen is None or state.turn - seen >= fb.empty_months)
        if c.empty:
            assert c.archetype == EMPTY and c.mult in (
                fb.empty_mult,
                fb.empty_mult * fb.crowded_mult,
            )


def test_empty_categories_come_first_in_their_order() -> None:
    keys = ["a", "b", "c", "d"]
    weather = {"c": Climate(3.0, True, EMPTY), "a": Climate(1.5), "d": Climate(3.0, True, EMPTY)}
    assert order([0, 1, 2, 3], keys, weather) == [2, 3, 0, 1]
    assert order([0, 1, 2, 3], keys, {}) == [0, 1, 2, 3]


def test_a_founded_startup_holds_its_gaps_strategy(loaded: LoadedData) -> None:
    data = loaded.game_data
    state = fresh_game(loaded).evolve(turn=JAN_2026)
    company = next(c for c in state.rivals() if c.personality is not None and c.parent_id is None)
    after = founded_as(state, company.id, Climate(3.0, True, EMPTY))
    assert archetype_key(after, after.company(company.id), data) == EMPTY
    assert founded_as(state, company.id, Climate()) is state


def test_founding_is_seeded_and_empty_categories_may_pass_the_cap(loaded: LoadedData) -> None:
    b, data = loaded.balance, loaded.game_data
    state = fresh_game(loaded).evolve(turn=JAN_2026)
    one = found_startups(state, RngFactory(7), b, data)
    two = found_startups(state, RngFactory(7), b, data)
    assert one[2] == two[2]
    cap = b.rivals.startup.max_alive + b.strategy.founding.empty_extra
    for seed in range(1, 6):
        after, _, _ = found_startups(state, RngFactory(seed), b, data)
        assert len(alive_startups(after, data)) <= max(cap, len(alive_startups(state, data)))
