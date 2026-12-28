"""M77 (formulas.md 71.5): chemistry the player can read, all of it from labels."""

from __future__ import annotations

from dataclasses import replace

from hypothesis import given, settings
from hypothesis import strategies as st

from tests.unit.test_m63_hidden import LOADED, B, _team
from tst.api import careers_views as cv
from tst.sim.people.mentoring import chemistry_factors
from tst.sim.people.relationships import Relationship, pair_key
from tst.sim.state import GameState, with_relationship


def _with(state: GameState, a: int, b: int, value: float, months: int = 24) -> GameState:
    lo, hi = pair_key(a, b)
    return with_relationship(
        state, Relationship(a=lo, b=hi, value=value, start=0.0, since_turn=state.turn - months)
    )


def test_a_typical_team_shows_a_non_zero_effect() -> None:
    """Playtest 8: every team read 0%. A settled team of neutral pairs shows its part."""
    state, (a, b, c) = _team()
    for x, y in ((a, b), (a, c), (b, c)):
        state = _with(state, x, y, 12.0)
    (unit,) = cv.chemistry_out(state, LOADED)
    assert 0 < unit.effect_pct <= 5
    true = 100 * (chemistry_factors(state, 1, B)[None] - 1)
    assert abs(true - unit.effect_pct) < 2


def test_the_pairs_that_drive_it() -> None:
    state, (a, b, c) = _team()
    state = _with(_with(_with(state, a, b, 70.0), a, c, -35.0), b, c, 0.0)
    (unit,) = cv.chemistry_out(state, LOADED)
    assert {unit.helps[0].a_id, unit.helps[0].b_id} == {a, b}
    assert [{p.a_id, p.b_id} for p in unit.hurts] == [{a, c}]
    assert unit.hurts[0].effect_pct < 0 < unit.helps[0].effect_pct


@settings(max_examples=40, deadline=None)
@given(st.lists(st.floats(-100, 100), min_size=3, max_size=3), st.integers(0, 40))
def test_shown_effects_stay_within_the_bound(values: list[float], months: int) -> None:
    state, (a, b, c) = _team()
    for (x, y), v in zip(((a, b), (a, c), (b, c)), values, strict=True):
        state = _with(state, x, y, v, months)
    (unit,) = cv.chemistry_out(state, LOADED)
    bound = 100 * B.chemistry.max_effect
    assert abs(unit.effect_pct) <= bound and abs(unit.effect_pct_next_year) <= bound


def test_two_values_under_one_label_read_the_same() -> None:
    state, (a, b, _) = _team()
    one, two = _with(state, a, b, 2.0), _with(state, a, b, 15.0)
    assert cv.chemistry_out(one, LOADED) == cv.chemistry_out(two, LOADED)
    assert chemistry_factors(one, 1, B) != chemistry_factors(two, 1, B)
    move = cv.chemistry_move_out
    assert move(one, a, None, LOADED) == move(two, a, None, LOADED)


def test_a_move_predicts_both_teams() -> None:
    from tst.sim.org.models import OrgUnit

    state, (a, b, c) = _team()
    state = _with(_with(_with(state, a, b, 70.0), a, c, -35.0), b, c, -35.0)
    unit = OrgUnit(900, 1, "team", "Two", None, None, None, 0)
    state = state.evolve(
        units=(*state.units, unit),
        employments=tuple(
            replace(e, unit_id=900) if e.person_id == c else e for e in state.employments
        ),
    )
    back = cv.chemistry_move_out(state, c, None, LOADED)
    assert back.leaves is not None and back.leaves.name == "Two"
    assert back.joins.effect_pct_after < back.joins.effect_pct  # c gets on with neither
    stay = cv.chemistry_move_out(state, b, 900, LOADED)
    assert stay.joins.effect_pct == 0.0 > stay.joins.effect_pct_after
    assert stay.leaves is not None
