"""M76 deputies and succession (formulas.md 70.1, 70.2): naming, proposing (seeded), stepping up
on the same terms, vacancies and how they end, and stalled areas."""

from __future__ import annotations

from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.unit.test_m76_silence import LOADED, RICH, B, company, month, resign
from tst.sim.actions import AcceptDeputies, SetAreaOwner, SetDeputy, TakeBackArea, apply_action
from tst.sim.automation import owners, succession
from tst.sim.automation.models import AreaDecision, AreaOwner, Deputy
from tst.sim.errors import InvalidActionError, OrgRuleError
from tst.sim.ledger import CASH, USD
from tst.sim.rng import RngFactory
from tst.sim.state import (
    GameState,
    with_area_owner,
    with_employment,
    without_area_owner,
)

FOUNDER = 1
RECRUITER = 2  # runs Hiring
DATA = LOADED.game_data


def act(state: GameState, action) -> GameState:  # type: ignore[no-untyped-def]
    out = apply_action(state, action, RngFactory(1), B, DATA, {(1, CASH, USD): RICH}, seq=1)
    return out.new_state


def crew(level: str = "senior") -> GameState:
    """The five delegates and two more recruiters (20 and 21) who could run Hiring."""
    from tests.helpers import make_person, with_employee

    state = company()
    for pid in (20, 21):
        state = with_employee(
            LOADED, state, make_person(LOADED, pid, "recruiter", level), 11_000_000
        )
    owner = state.area_owner(1, "hiring")
    assert owner is not None
    return with_area_owner(
        state,
        replace(owner, limit_cents=7_654_321, answer_events=False, guardrails=(("x", 2.0),)),
    )


def templates(logs) -> list[str]:  # type: ignore[no-untyped-def]
    return [i.template for i in logs if i.template]


def test_naming_a_deputy_is_free_and_only_for_someone_who_could_run_the_area() -> None:
    state = crew()
    before = state.person_state(FOUNDER).energy
    named = act(state, SetDeputy(FOUNDER, "hiring", 20))
    assert named.succession.deputy(1, "hiring") == Deputy(1, "hiring", 20, "named", state.turn)
    assert named.person_state(FOUNDER).energy == before
    with pytest.raises(OrgRuleError, match="cannot be its deputy"):
        act(state, SetDeputy(FOUNDER, "hiring", RECRUITER))
    with pytest.raises(OrgRuleError, match="could not run Hiring"):
        act(state, SetDeputy(FOUNDER, "hiring", 3))  # the finance manager
    with pytest.raises(InvalidActionError, match="someone first"):
        act(state, SetDeputy(FOUNDER, "press", 20))
    assert act(named, SetDeputy(FOUNDER, "hiring", None)).succession.deputies == ()


def test_the_deputy_steps_up_the_month_the_delegate_resigns_on_the_same_terms() -> None:
    state = act(crew(), SetDeputy(FOUNDER, "hiring", 20))
    old = state.area_owner(1, "hiring")
    result = month(resign(state, RECRUITER))
    after = result.new_state
    new = after.area_owner(1, "hiring")
    assert old is not None and new is not None
    assert replace(new, person_id=old.person_id, since_turn=old.since_turn) == old
    assert (new.person_id, after.succession.vacancies) == (20, ())
    (item,) = [i for i in result.log_items if i.template == "deputy_stepped_up"]
    assert dict(item.params)["areas"] == "Hiring"
    assert "area_returned" not in templates(result.log_items)
    from tst.db.inbox import render

    title, _ = render(item, LOADED.game_data.inbox_templates)
    assert title == f"{succession.full_name(after, 20)} now runs Hiring"


def test_a_proposed_deputy_does_not_step_up_until_the_player_agrees() -> None:
    state, _ = succession.month_end(crew(), RngFactory(3), B, DATA)
    proposed = state.succession.deputy(1, "hiring")
    assert proposed is not None and proposed.status == "proposed"
    after, logs = succession.hand_over(resign(state, RECRUITER), B, DATA)
    assert templates(logs) == ["area_returned"]
    assert [v.area for v in after.succession.vacancies] == ["hiring"]
    agreed = act(state, AcceptDeputies(FOUNDER))
    after, logs = succession.hand_over(resign(agreed, RECRUITER), B, DATA)
    owner = after.area_owner(1, "hiring")
    assert owner is not None and owner.person_id == proposed.person_id
    assert templates(logs) == ["deputy_stepped_up"]


def test_the_proposal_is_seeded_keyed_and_from_displayed_scores_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = crew()
    a = succession.propose(state, RngFactory(5), B, DATA).succession.deputies
    assert a == succession.propose(state, RngFactory(5), B, DATA).succession.deputies
    index = owners.area_index(B, "hiring")
    noise = succession.proposal_draws(RngFactory(5), state.turn, 1, index).normal(0.0, 1.5, 2)
    direct = RngFactory(5).stream(state.turn, "succession", 0, 1, index).normal(0.0, 1.5, 2)
    assert list(noise) == list(direct)
    shown = [owners.shown_area_score(state, 1, "hiring", p, B) for p in (20, 21)]
    best = 20 if shown[0] + noise[0] >= shown[1] + noise[1] else 21
    (hiring,) = [d for d in a if d.area == "hiring"]
    assert hiring.person_id == best

    def never(*_: object) -> float:
        raise AssertionError("a proposal read a true score")

    monkeypatch.setattr(owners, "true_area_score", never)
    monkeypatch.setattr(owners, "true_score", never)
    assert succession.propose(state, RngFactory(5), B, DATA).succession.deputies == a


def test_a_declined_proposal_waits_and_names_someone_else() -> None:
    state = succession.propose(crew(), RngFactory(5), B, DATA)
    first = state.succession.deputy(1, "hiring")
    assert first is not None
    state = act(state, SetDeputy(FOUNDER, "hiring", None))
    declined = state.succession.deputy(1, "hiring")
    assert declined is not None and declined.status == "declined"
    assert succession.proposals(state, B) == ()
    wait = B.automation.repropose_months
    soon = state.evolve(turn=state.turn + wait - 1)
    assert succession.propose(soon, RngFactory(5), B, DATA).succession == soon.succession
    later = state.evolve(turn=state.turn + wait)
    again = succession.propose(later, RngFactory(5), B, DATA).succession.deputy(1, "hiring")
    assert again is not None and {again.person_id, first.person_id} == {20, 21}


def test_a_vacancy_keeps_the_terms_and_ends_when_the_area_is_given_or_switched_off() -> None:
    state = month(resign(crew(), RECRUITER)).new_state
    (vacancy,) = state.succession.vacancies
    assert (vacancy.area, vacancy.limit_cents) == ("hiring", 7_654_321)
    given = act(state, SetAreaOwner(FOUNDER, "hiring", 20))
    owner = given.area_owner(1, "hiring")
    assert given.succession.vacancies == () and owner is not None
    assert (owner.limit_cents, owner.answer_events, owner.guardrails) == (
        7_654_321,
        False,
        (("x", 2.0),),
    )
    energy = state.person_state(FOUNDER).energy
    off = act(state, TakeBackArea(FOUNDER, "hiring"))
    assert off.succession.vacancies == () and off.person_state(FOUNDER).energy == energy
    with pytest.raises(InvalidActionError, match="already manage"):
        act(off, TakeBackArea(FOUNDER, "hiring"))


def test_taking_an_area_back_leaves_no_vacancy() -> None:
    state = act(act(crew(), SetDeputy(FOUNDER, "hiring", 20)), TakeBackArea(FOUNDER, "hiring"))
    assert state.succession.vacancies == () and state.succession.deputies == ()
    assert all(v.area != "hiring" for v in month(state).new_state.succession.vacancies)


def test_an_owner_who_withdraws_their_notice_gets_the_vacant_area_back() -> None:
    leaving = resign(crew(), RECRUITER)
    vacant, _ = succession.hand_over(leaving, B, DATA)
    e = vacant.employment_of(RECRUITER)
    assert e is not None and [v.area for v in succession.vacancies(vacant, B)] == ["hiring"]
    stays = with_employment(vacant, replace(e, status="active", end_turn=None, end_reason=None))
    assert succession.vacancies(stays, B) == ()  # no longer said, at once
    back, logs = succession.hand_over(stays, B, DATA)
    owner = back.area_owner(1, "hiring")
    assert owner is not None and (owner.person_id, owner.limit_cents) == (RECRUITER, 7_654_321)
    assert templates(logs) == ["area_kept"] and back.succession.vacancies == ()


def test_a_vacancy_outlasts_the_leaver_in_the_state() -> None:
    """Found replaying card 13: a person gone for years is no longer loaded, and What next, the
    Automation screen and the month all looked them up."""
    vacant, _ = succession.hand_over(resign(crew(), RECRUITER), B, DATA)
    gone = vacant.evolve(
        people=tuple(p for p in vacant.people if p.id != RECRUITER),
        employments=tuple(e for e in vacant.employments if e.person_id != RECRUITER),
    )
    (vacancy,) = succession.vacancies(gone, B)
    assert vacancy.name in succession.unowned_text(gone, [vacancy], B)
    after, logs = succession.hand_over(gone, B, DATA)
    assert after.succession.vacancies == gone.succession.vacancies and logs == []


def test_moving_an_area_keeps_its_terms() -> None:
    moved = act(crew(), SetAreaOwner(FOUNDER, "hiring", 20)).area_owner(1, "hiring")
    assert moved is not None
    assert (moved.person_id, moved.limit_cents, moved.answer_events) == (20, 7_654_321, False)
    raised = act(crew(), SetAreaOwner(FOUNDER, "hiring", 20, limit_cents=9)).area_owner(1, "hiring")
    assert raised is not None and raised.limit_cents == 9


def test_one_item_names_every_area_a_leaver_ran() -> None:
    state = crew()
    owner = state.area_owner(1, "hiring")
    assert owner is not None
    state = with_area_owner(state, replace(owner, area="support", priority=1))
    _, logs = succession.hand_over(resign(state, RECRUITER), B, DATA)
    returned = [dict(i.params)["areas"] for i in logs if i.template == "area_returned"]
    assert returned[-1] == "Hiring" or "Hiring" in " ".join(map(str, returned))


def test_an_area_with_no_budget_or_no_time_is_said_once_when_it_stalls() -> None:
    state = crew()
    state = with_area_owner(state, AreaOwner(1, "exploration", RECRUITER, 1, 0, 0))
    after, logs = succession.stalled(state, B)
    assert [(x.area, x.reason) for x in after.succession.stalls] == [("exploration", "budget")]
    assert templates(logs) == ["area_stalled"]
    again, logs = succession.stalled(after, B)
    assert logs == [] and again == after
    funded = without_area_owner(after, 1, "exploration")
    funded = with_area_owner(
        funded, AreaOwner(1, "exploration", RECRUITER, 1, 0, 0, budget_cents=100)
    )
    assert succession.stalled(funded, B)[0].succession.stalls == ()
    # two months in a row with no time
    t = state.turn
    short = [AreaDecision(1, t - i, 0, "hiring", RECRUITER, "no_time", "no time") for i in (1, 0)]
    one = crew().evolve(area_decisions=(short[1],))
    assert succession.stalled(one, B)[0].succession.stalls == ()
    two, _ = succession.stalled(crew().evolve(area_decisions=tuple(short)), B)
    assert [(x.area, x.reason) for x in two.succession.stalls] == [("hiring", "time")]


@settings(max_examples=40, deadline=None)
@given(
    leaving=st.sets(st.sampled_from([2, 3, 4, 5, 6, 20, 21])),
    named=st.booleans(),
)
def test_every_area_is_always_owned_vacant_or_never_was(leaving: set[int], named: bool) -> None:
    """Whoever leaves, no area disappears: each of the five is owned by someone still able to
    run it, or is a vacancy, and never both."""
    state = crew()
    if named:
        state = succession.set_deputy(state, Deputy(1, "hiring", 20, "named", 0), B)
    after, _ = succession.hand_over(resign(state, *leaving), B, DATA)
    owned = {o.area for o in after.area_owners}
    vacant = {v.area for v in after.succession.vacancies}
    assert owned | vacant == {o.area for o in state.area_owners} and not owned & vacant
    assert all(owners.valid_owner(after, o, B) for o in after.area_owners)
    if named and 2 in leaving and 20 not in leaving:
        assert "hiring" in owned
