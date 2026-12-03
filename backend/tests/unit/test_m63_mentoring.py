"""M63 sub-task 4 (docs/formulas.md 68.4): mentor pairs (their rules, M_pair, the mentor's
time cost, lapsing) and a unit's chemistry, bounded to +/- max_effect, for the player's
people only."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.helpers import fresh_game, make_person, with_employee
from tst.loader import load_all
from tst.sim.actions import apply_action
from tst.sim.errors import InvalidActionError
from tst.sim.people import mentoring as mt
from tst.sim.people.mentoring import AssignMentor, EndMentoring
from tst.sim.rng import RngFactory
from tst.sim.state import GameState

LOADED = load_all(Path(__file__).resolve().parents[2] / "data")
B, D = LOADED.balance, LOADED.game_data
SALARY = 10_000_000
RICH = {(1, "1000_cash", "USD"): 10**14}


def _apply(state: GameState, action: object) -> GameState:
    out = apply_action(
        state,
        action,  # type: ignore[arg-type]
        RngFactory(state.save_meta.master_seed),
        B,
        D,
        RICH,  # type: ignore[arg-type]
        seq=1,
    )
    return out.new_state


def _hire(state: GameState, level: str, role: str = "software_engineer") -> tuple[GameState, int]:
    pid, ids = state.next_ids.take("person")
    state = replace(state, next_ids=ids)
    return with_employee(LOADED, state, make_person(LOADED, pid, role, level), SALARY), pid


def _team() -> tuple[GameState, int, int, int]:
    state = replace(fresh_game(LOADED), turn=24)
    state, mentor = _hire(state, "senior")
    state, mentee = _hire(state, "junior")
    f = state.founder_of(state.player.id)
    assert f is not None
    return state, f.id, mentor, mentee


def test_assign_and_end_a_pair() -> None:
    state, fid, mentor, mentee = _team()
    state = _apply(state, AssignMentor(fid, mentee, mentor))
    pair = state.careers.mentor_of(mentee)
    assert pair is not None and pair.mentor_id == mentor and pair.start_turn == state.turn
    assert mt.mentor_load(state, B) == {mentor: pytest.approx(1 - B.mentoring.time_cost)}
    state = _apply(state, EndMentoring(fid, mentee))
    assert state.careers.mentor_of(mentee) is None


def test_the_pair_rules() -> None:
    state, fid, mentor, mentee = _team()
    with pytest.raises(InvalidActionError, match="mentee is"):
        _apply(state, AssignMentor(fid, mentor, mentee))
    with pytest.raises(InvalidActionError, match="themselves"):
        _apply(state, AssignMentor(fid, mentee, mentee))
    state, other = _hire(state, "mid", "account_executive")
    if mt.skill_family("account_executive", D) != mt.skill_family("software_engineer", D):
        with pytest.raises(InvalidActionError, match="skill family"):
            _apply(state, AssignMentor(fid, other, mentor))
    state = _apply(state, AssignMentor(fid, mentee, mentor))
    with pytest.raises(InvalidActionError, match="already have"):
        _apply(state, AssignMentor(fid, mentee, mentor))
    for _ in range(B.mentoring.max_mentees - 1):
        state, extra = _hire(state, "junior")
        state = _apply(state, AssignMentor(fid, extra, mentor))
    state, last = _hire(state, "junior")
    with pytest.raises(InvalidActionError, match="at most"):
        _apply(state, AssignMentor(fid, last, mentor))


def test_pair_factor_values() -> None:
    m = B.mentoring
    assert mt.pair_factor(m.q_mid, m.r_span, B) == pytest.approx(1.0)
    assert mt.pair_factor(m.q_mid + m.q_span, m.r_span, B) == pytest.approx(1 + m.gain)
    assert mt.pair_factor(20, -m.r_span, B) == pytest.approx(1 - m.clash)
    assert mt.pair_factor(20, 0, B) == pytest.approx(1.0)


@settings(max_examples=60, deadline=None)
@given(st.floats(1, 20), st.floats(-100, 100))
def test_pair_factor_bounded(skill: float, rel: float) -> None:
    f = mt.pair_factor(skill, rel, B)
    assert 1 - B.mentoring.clash - 1e-9 <= f <= 1 + B.mentoring.gain + 1e-9


def test_a_pair_lapses_when_the_mentee_is_promoted() -> None:
    state, fid, mentor, mentee = _team()
    state = _apply(state, AssignMentor(fid, mentee, mentor))
    assert mt.lapse_pairs(state, B, D) is state
    emp = state.employment_of(mentee)
    assert emp is not None
    others = tuple(e for e in state.employments if e.id != emp.id)
    promoted = replace(emp, level="senior")
    state = state.evolve(employments=tuple(sorted((*others, promoted), key=lambda e: e.id)))
    assert mt.lapse_pairs(state, B, D).careers.mentors == ()


def test_chemistry_is_bounded_and_player_only() -> None:
    state, _fid, _m, _e = _team()
    factors = mt.chemistry_factors(state, state.player.id, B)
    assert factors
    for f in factors.values():
        assert 1 - B.chemistry.max_effect - 1e-9 <= f <= 1 + B.chemistry.max_effect + 1e-9
    rival = next((c for c in state.companies if not c.is_player), None)
    if rival is not None:
        assert mt.chemistry_factors(state, rival.id, B) == {}


@settings(max_examples=60, deadline=None)
@given(st.lists(st.floats(-100, 100), min_size=1, max_size=6), st.integers(0, 40))
def test_unit_chemistry_within_one(values: list[float], months: int) -> None:
    from tst.sim.people.relationships import Relationship

    rels = tuple(
        Relationship(a=1, b=2 + i, value=v, start=v, since_turn=0) for i, v in enumerate(values)
    )
    state = replace(fresh_game(LOADED), turn=months).evolve(relationships=rels)
    members = tuple(range(1, len(values) + 2))
    c = mt.unit_chemistry(state, members, B)
    assert -1.0 <= c <= 1.0
