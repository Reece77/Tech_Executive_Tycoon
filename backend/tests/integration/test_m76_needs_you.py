"""M76 (formulas.md 70.2) in a played save: an area left without an owner is a Needs you item
from the month it happens until it is given to someone or switched off, however long that takes
and whether or not the item was read; the records survive a save and load."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from sqlalchemy import select

from tests.helpers import answer_events, fund_save, make_person, with_employee
from tst.api.automation_views import automation_out
from tst.db import inbox
from tst.db.models import NetworkRow
from tst.db.repository import create_save, load_state, open_session, run_action, run_turn
from tst.db.state_io import sync_state
from tst.loader import LoadedData
from tst.sim.actions import Fire, SetAreaOwner, SetDeputy, TakeBackArea
from tst.sim.automation import succession
from tst.sim.automation.models import (
    Deputy,
    Notice,
    StaffMonth,
    Stall,
    SuccessionState,
    Vacancy,
)
from tst.sim.state import reach_stage, with_company, with_employment
from tst.sim.whatnext import what_next

FIRST, SECOND = 500, 501  # two senior recruiters


@pytest.fixture
def save(tmp_path: Path, loaded: LoadedData) -> Path:
    """Stage 3, the first recruiter runs Hiring."""
    path = create_save(
        "speaks", 7, "ex_big_tech_founders", company_name="Nova", data=loaded, save_dir=tmp_path
    )
    with open_session(path) as session, session.begin():
        old = load_state(session)
        state = old
        for pid in (FIRST, SECOND):
            state = with_employee(
                loaded, state, make_person(loaded, pid, "recruiter", "senior"), 12_000_000
            )
        state = with_company(state, reach_stage(state.player, 3, 0))
        state = replace(state, next_ids=replace(state.next_ids, person=SECOND + 1))
        sync_state(session, old, state)
    fund_save(path, 10**12)
    run_action(path, loaded, SetAreaOwner(_founder(path), "hiring", FIRST))
    return path


def _founder(path: Path) -> int:
    with open_session(path) as session:
        state = load_state(session)
    founder = state.founder_of(state.player.id)
    assert founder is not None
    return founder.id


def _resign(path: Path, person_id: int) -> None:
    with open_session(path) as session, session.begin():
        old = load_state(session)
        e = old.employment_of(person_id)
        assert e is not None
        leaving = replace(e, status="notice", end_turn=old.turn + 1, end_reason="resigned")
        sync_state(session, old, with_employment(old, leaving))


def _needs(path: Path, loaded: LoadedData) -> list[str]:
    with open_session(path) as session:
        state = load_state(session)
        only = inbox.needs_you(state, loaded.balance)
        rows = inbox.list_inbox(session, state.player.id, archived=False, only=only)
    return [r.title for r in rows if r.template in ("area_returned", "area_stalled")]


def _month(path: Path, loaded: LoadedData) -> None:
    answer_events(path, loaded)
    run_turn(path, loaded)


def test_a_vacant_area_stays_in_needs_you_until_it_is_dealt_with(
    save: Path, loaded: LoadedData
) -> None:
    _resign(save, FIRST)
    assert _needs(save, loaded) == []
    _month(save, loaded)
    assert _needs(save, loaded) == ["Hiring has no owner"]
    with open_session(save) as session, session.begin():
        inbox.mark_all_read(session, load_state(session).player.id)
    for _ in range(loaded.balance.inbox.auto_archive_months + 1):
        _month(save, loaded)
    assert _needs(save, loaded) == ["Hiring has no owner"]  # read, old, and still there
    run_action(save, loaded, SetAreaOwner(_founder(save), "hiring", SECOND))
    assert _needs(save, loaded) == []


def test_switching_the_area_off_answers_it(save: Path, loaded: LoadedData) -> None:
    _resign(save, FIRST)
    _month(save, loaded)
    run_action(save, loaded, TakeBackArea(_founder(save), "hiring"))
    assert _needs(save, loaded) == []


def test_with_a_deputy_named_nothing_needs_the_player(save: Path, loaded: LoadedData) -> None:
    run_action(save, loaded, SetDeputy(_founder(save), "hiring", SECOND))
    _resign(save, FIRST)
    _month(save, loaded)
    assert _needs(save, loaded) == []
    with open_session(save) as session:
        state = load_state(session)
        titles = [r.title for r in inbox.list_inbox(session, state.player.id)]
    owner = state.area_owner(state.player.id, "hiring")
    assert owner is not None and owner.person_id == SECOND
    second = state.person(SECOND)
    assert f"{second.first_name} {second.last_name} now runs Hiring" in titles


def test_every_succession_record_survives_a_save(save: Path) -> None:
    records = SuccessionState(
        deputies=(Deputy(1, "hiring", SECOND, "proposed", 3),),
        vacancies=(Vacancy(1, "press", 9, "A B", -4, 5, False, True, 6, (("x", 1.5),)),),
        stalls=(Stall(1, "exploration", "budget", 2),),
        staff=(StaffMonth(2, 40), StaffMonth(3, 38, (7, 8))),
        notices=(Notice("launch_ready", 1, 4), Notice("headcount_fall", 3, 30, 41)),
    )
    with open_session(save) as session, session.begin():
        old = load_state(session)
        sync_state(session, old, old.evolve(succession=records))
    with open_session(save) as session, session.begin():
        state = load_state(session)
        assert state.succession == records
        fewer = replace(records, vacancies=(), staff=records.staff[1:])
        sync_state(session, state, state.evolve(succession=fewer))
    with open_session(save) as session:
        assert load_state(session).succession == fewer


def test_key_people_who_left_and_are_no_longer_loaded_are_still_named(
    save: Path, loaded: LoadedData
) -> None:
    """Found by the 2069 timing save: the first leaver was gone from the state when the second
    gave notice, and the month could not be played."""
    with open_session(save) as session:
        name = load_state(session).person(FIRST)
    _resign(save, FIRST)
    _month(save, loaded)
    _month(save, loaded)
    with open_session(save) as session, session.begin():  # off the job market too
        old = load_state(session)
        rest = tuple(a for a in old.free_agents if a.person_id != FIRST)
        sync_state(session, old, old.evolve(free_agents=rest))
        for row in session.scalars(select(NetworkRow).where(NetworkRow.person_id == FIRST)):
            session.delete(row)
    with open_session(save) as session:
        left = load_state(session)
        assert all(p.id != FIRST for p in left.people)
        assert [d.name for d in left.departures] == [f"{name.first_name} {name.last_name}"]
    _resign(save, SECOND)
    _month(save, loaded)
    with open_session(save) as session:
        state = load_state(session)
        rows = inbox.list_inbox(session, state.player.id, archived=False)
    (row,) = [r for r in rows if r.template == "key_people_leaving"]
    assert f"{name.first_name} {name.last_name}" in row.body


def test_an_owner_fired_between_months_leaves_an_area_the_player_is_told_of(
    save: Path, loaded: LoadedData
) -> None:
    run_action(save, loaded, Fire(_founder(save), FIRST))
    with open_session(save) as session:
        state = load_state(session)
    assert [v.area for v in succession.vacancies(state, loaded.balance)] == ["hiring"]
    screen = automation_out(state, 10**12, loaded, False)
    (hiring,) = [a for a in screen.areas if a.area == "hiring"]
    assert hiring.vacant is not None
    items = what_next(state, 10**12, loaded.balance, loaded.game_data)
    assert "no_owner" in [i.key for i in items]
    _month(save, loaded)
    assert _needs(save, loaded) == ["Hiring has no owner"]


def test_an_owner_fired_with_a_deputy_named_shows_the_deputy_at_once(
    save: Path, loaded: LoadedData
) -> None:
    run_action(save, loaded, SetDeputy(_founder(save), "hiring", SECOND))
    run_action(save, loaded, Fire(_founder(save), FIRST))
    with open_session(save) as session:
        screen = automation_out(load_state(session), 10**12, loaded, False)
    (hiring,) = [a for a in screen.areas if a.area == "hiring"]
    assert hiring.owner is not None and hiring.owner.person_id == SECOND
    assert hiring.vacant is None and hiring.deputy is None
    _month(save, loaded)
    with open_session(save) as session:
        state = load_state(session)
    owner = state.area_owner(state.player.id, "hiring")
    assert owner is not None and owner.person_id == SECOND
