"""M70 sub-task 5 (docs/formulas.md 69.7): courses toward potential, their time and morale, a
unit's budget spent by the hiring area's owner, and the training centre."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.helpers import fresh_game, make_person, with_employee
from tst.loader import load_all
from tst.sim.actions import apply_action
from tst.sim.automation.models import AreaOwner
from tst.sim.errors import InvalidActionError
from tst.sim.facilities.models import Facility
from tst.sim.ledger import CASH, GENERAL_ADMIN
from tst.sim.org.models import OrgUnit
from tst.sim.people.careers import CareerRecord
from tst.sim.people.models import role_ability
from tst.sim.rng import RngFactory
from tst.sim.state import GameState, with_person
from tst.sim.talent import training as tr
from tst.sim.talent.actions import BookCourse, BuildTrainingCentre, SetTrainingBudget
from tst.sim.talent.phase import talent_month

LOADED = load_all(Path(__file__).resolve().parents[2] / "data")
B, D = LOADED.balance, LOADED.game_data
RICH = {(1, "1000_cash", "USD"): 10**14}
ROLE = "software_engineer"


def _apply(state: GameState, action: object) -> tuple[GameState, tuple[object, ...]]:
    out = apply_action(
        state,
        action,  # type: ignore[arg-type]
        RngFactory(state.save_meta.master_seed),
        B,
        D,
        RICH,  # type: ignore[arg-type]
        seq=1,
    )
    return out.new_state, tuple(out.ledger_entries)


def _month(state: GameState) -> GameState:
    out, _, _ = talent_month(state, RngFactory(1), B, D)
    return out.evolve(turn=out.turn + 1)


def _founder(state: GameState) -> int:
    f = state.founder_of(1)
    assert f is not None
    return f.id


def _staffed(pa_gap: float = 40.0, level: str = "junior") -> tuple[GameState, int]:
    state = fresh_game(LOADED).evolve(turn=30)
    pid, ids = state.next_ids.take("person")
    state = state.evolve(next_ids=ids)
    person = make_person(LOADED, pid, role=ROLE, level=level)
    ca = role_ability(person.skills, D.role(ROLE))
    person = replace(person, potential_ability=min(200.0, ca + pa_gap))
    state = with_employee(LOADED, state, person, 5_000_000)
    return state, pid


def test_a_course_is_paid_at_booking_on_general_admin() -> None:
    state, pid = _staffed()
    state, entries = _apply(state, BookCourse(_founder(state), pid, "technical", "advanced"))
    (entry,) = entries
    lines = {line.account: line.amount for line in entry.lines}  # type: ignore[attr-defined]
    assert lines == {GENERAL_ADMIN: 600_000, CASH: -600_000}
    c = state.talent.course(pid)
    assert c is not None and (c.start_turn, c.end_turn) == (30, 31)
    with pytest.raises(InvalidActionError):
        _apply(state, BookCourse(_founder(state), pid, "technical", "foundation"))


def test_a_course_raises_the_family_toward_potential() -> None:
    state, pid = _staffed(pa_gap=60.0)
    role = D.role(ROLE)
    before = state.person(pid).skills
    state, _ = _apply(state, BookCourse(_founder(state), pid, "technical", "expert"))
    for _ in range(3):
        state = _month(state)
    after = state.person(pid).skills
    keys = tr.family_skills(role, "technical", D)
    assert keys
    for k in keys:  # full room each month: 2.4 over the course
        assert after[k] == pytest.approx(min(20.0, before[k] + 2.4))
    for k in D.skill_keys:
        if k not in keys:
            assert after[k] == before[k]
    assert state.talent.course(pid) is None


def test_no_room_no_gain() -> None:
    state, pid = _staffed(pa_gap=0.0)
    before = state.person(pid).skills
    state, _ = _apply(state, BookCourse(_founder(state), pid, "technical", "foundation"))
    state = _month(state)
    assert state.person(pid).skills == before


def test_a_person_on_a_course_gives_up_time_share_of_their_output() -> None:
    state, pid = _staffed()
    assert tr.course_load(state, {}, B) == {}
    state, _ = _apply(state, BookCourse(_founder(state), pid, "technical", "foundation"))
    assert tr.course_load(state, {pid: 0.9}, B) == {pid: pytest.approx(0.9 * 0.8)}


@pytest.mark.parametrize(
    ("ambitions", "points"), [(("learning",), 3.0), (("money",), 0.0), (("impact",), 1.0)]
)
def test_the_end_of_a_course_moves_morale_by_ambition(
    ambitions: tuple[str, ...], points: float
) -> None:
    state, pid = _staffed()
    record = CareerRecord(pid, 1, ambitions, 0, "junior", 0, 50.0, 0, 0)
    state = state.evolve(careers=replace(state.careers, records=(record,)))
    state, _ = _apply(state, BookCourse(_founder(state), pid, "technical", "foundation"))
    morale = state.person_state(pid).morale
    assert morale is not None
    state = _month(state)
    after = state.person_state(pid).morale
    assert after is not None
    assert after - morale == pytest.approx(min(points, 100 - morale))


def test_a_live_training_centre_cuts_cost_and_lifts_gain() -> None:
    state, _ = _staffed()
    assert tr.course_cost(state, 1, "expert", B) == 1_500_000
    fid, ids = state.next_ids.take("facility")
    centre = Facility(fid, 1, "training_centre", "north_america", 50, 50, 0, 0, 0, 0, 1.0)
    centre = replace(centre, status="live")
    state = state.evolve(next_ids=ids, facilities=(*state.facilities, centre))
    assert tr.course_cost(state, 1, "expert", B) == round(1_500_000 * 0.7)
    assert tr.course_gain(state, 1, "expert", B) == pytest.approx(2.4 * 1.25)


def test_a_training_centre_is_ordered_from_training() -> None:
    state, _ = _staffed()
    state, _ = _apply(state, BuildTrainingCentre(_founder(state), "north_america", 50))
    (f,) = [f for f in state.facilities if f.kind == "training_centre"]
    assert f.status == "building" and f.capacity == 50
    with pytest.raises(InvalidActionError):
        _apply(state, BuildTrainingCentre(_founder(state), "north_america", 33))


def test_the_budgets_owner_books_the_widest_displayed_gap() -> None:
    state, pid = _staffed(pa_gap=50.0)
    uid, ids = state.next_ids.take("unit")
    unit = OrgUnit(uid, 1, "team", "Platform", None, None, None, 0)
    state = state.evolve(next_ids=ids, units=(*state.units, unit))
    e = state.employment_of(pid)
    assert e is not None
    state = state.evolve(
        employments=tuple(
            replace(x, unit_id=unit.id) if x.id == e.id else x for x in state.employments
        )
    )
    state, _ = _apply(state, SetTrainingBudget(_founder(state), unit.id, 1_000_000))
    state = _month(state)
    assert state.talent.course(pid) is None  # no owner: the player manages hiring
    oid, ids = state.next_ids.take("person")
    state = with_employee(
        LOADED,
        state.evolve(next_ids=ids),
        make_person(LOADED, oid, role="recruiter", level="senior"),
        9_000_000,
    )
    owner = AreaOwner(1, "hiring", oid, 500_000, 0, state.turn)  # type: ignore[call-arg]
    state = state.evolve(area_owners=(owner,))
    out, entries, logs = talent_month(state, RngFactory(1), B, D)
    (booked,) = [x for x in logs if x.template == "course_booked_by_delegate"]  # type: ignore[attr-defined]
    assert booked.link_id == pid  # type: ignore[attr-defined]
    (budget,) = out.talent.budgets
    assert budget.spent_cents == 200_000  # a junior's foundation course, under the limit
    assert [e.memo for e in entries] == [
        f"Training: {state.person(pid).first_name} {state.person(pid).last_name}"
    ]


@settings(max_examples=30, deadline=None)
@given(st.sampled_from(["foundation", "advanced", "expert"]), st.floats(-20, 120))
def test_course_skills_stay_within_1_and_20(level: str, gap: float) -> None:
    state, pid = _staffed(pa_gap=gap)
    person = state.person(pid)
    skills = person.skills.updated({k: 19.5 for k in D.skill_keys})
    state = with_person(state, replace(person, skills=skills, potential_ability=200.0))
    state, _ = _apply(state, BookCourse(_founder(state), pid, "technical", level))
    for _ in range(3):
        state = _month(state)
    for _, v in state.person(pid).skills.items:
        assert 1.0 <= v <= 20.0
