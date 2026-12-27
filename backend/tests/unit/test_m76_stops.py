"""M76 sub-task 4 (formulas.md 70.3): what stops a run. Key people leaving together, a slow fall
in headcount, one ordinary exit filed with the digest, and event filler that does not repeat."""

from __future__ import annotations

from dataclasses import replace

from hypothesis import given, settings
from hypothesis import strategies as st

from tests.unit.test_m76_silence import LOADED, RICH, B, company, month, resign
from tst.sim.alerts import Alert, alerts, observe, start_watch
from tst.sim.automation import succession
from tst.sim.automation.models import Notice, StaffMonth, SuccessionState
from tst.sim.events.triggers import key_people
from tst.sim.rng import RngFactory
from tst.sim.state import GameState, with_employment

DATA = LOADED.game_data


def _alerts(state: GameState) -> tuple[Alert, ...]:
    return tuple(
        a
        for a in alerts(state, RICH, B, DATA)
        if a.kind in ("key_exits", "headcount_fall", "no_owner")
    )


def _month_end(state: GameState) -> GameState:
    state = succession.staff_month(state, B)
    state, _ = succession.health(state, B)
    return state.evolve(turn=state.turn + 1)


def _heads(*staff: int) -> GameState:
    """A company whose month ends had `staff` people, checked at the last of them."""
    state = company().evolve(turn=len(staff) - 1)
    rows = tuple(StaffMonth(t, n) for t, n in enumerate(staff))
    return state.evolve(succession=SuccessionState(staff=rows))


def _notices(state: GameState) -> list[tuple[str, int, int]]:
    after, _ = succession.health(state, B)
    return [(n.kind, n.was, n.ref_id) for n in after.succession.notices]


def test_two_senior_people_leaving_in_a_quarter_stop_a_run_and_one_does_not() -> None:
    state = company(staff=6, level="senior")
    one = _month_end(resign(state, 20))
    assert [a.kind for a in _alerts(one)] == []
    two = _month_end(resign(one, 21))
    (alert,) = _alerts(two)
    assert alert.kind == "key_exits" and alert.text.startswith("2 key people")
    watch = start_watch(_alerts(one), 12, B)
    _, stop = observe(watch, _alerts(two), 12, B)
    assert stop is not None and stop.key == alert.key
    # those two are not counted again: a third alone says nothing new
    three = _month_end(resign(two, 22))
    assert [a.key for a in _alerts(three)] == [alert.key]


def test_exits_a_quarter_apart_juniors_and_people_who_stay_do_not_count() -> None:
    state = company(staff=6, level="senior")
    apart = _month_end(resign(state, 20))
    for _ in range(B.succession.key_exit_months):
        apart = _month_end(apart)
    assert _alerts(_month_end(resign(apart, 21))) == ()
    juniors = company(staff=6)
    assert _alerts(_month_end(resign(juniors, 20, 21, 22))) == ()
    stays = _month_end(resign(state, 20))
    e = stays.employment_of(20)
    assert e is not None
    stays = with_employment(stays, replace(e, status="active", end_turn=None, end_reason=None))
    assert _alerts(_month_end(resign(stays, 21))) == ()


def test_a_large_company_needs_a_tenth_of_its_key_people() -> None:
    small, large = company(staff=15, level="senior"), company(staff=26, level="senior")
    assert succession.key_exits_needed(small, B) == 2  # 20 key people
    assert succession.key_exits_needed(large, B) == 4  # 31: a tenth, rounded up


def test_headcount_fifteen_percent_down_in_six_months() -> None:
    assert _notices(_heads(40, 39, 38, 37, 36, 35)) == []  # 12.5%
    assert _notices(_heads(40, 39, 38, 37, 36, 35, 34)) == [("headcount_fall", 40, 34)]
    assert _notices(_heads(40, 39, 38, 37, 37, 36, 35, 34)) == []  # 40 is seven months back
    assert _notices(_heads(6, 5)) == []  # one person of six is one person leaving
    assert _notices(_heads(30, 40, 34)) == [("headcount_fall", 40, 34)]  # from the highest


def test_a_fall_that_goes_on_is_said_again_after_another_fifteen_percent() -> None:
    said = (Notice("headcount_fall", 1, 34, 40),)
    state = _heads(40, 34, 33, 30)
    state = state.evolve(succession=replace(state.succession, notices=said))
    assert _notices(state) == [("headcount_fall", 40, 34)]  # 34 to 30 is 12%
    more = _heads(40, 34, 33, 30, 28)
    more = more.evolve(succession=replace(more.succession, notices=said))
    assert _notices(more) == [("headcount_fall", 34, 28)]


@settings(max_examples=100, deadline=None)
@given(st.lists(st.integers(1, 200), min_size=1, max_size=7))
def test_a_fall_is_said_exactly_when_the_rule_holds(staff: list[int]) -> None:
    now, peak = staff[-1], max(staff)
    expected = peak - now >= 2 and now <= peak * (1 - B.succession.headcount_fall)
    assert bool(_notices(_heads(*staff))) == expected


def test_an_ordinary_resignation_goes_in_the_digest_and_a_key_one_in_the_inbox() -> None:
    from tst.sim.automation.digest import file_with_digest
    from tst.sim.log import inbox_item

    state = company(staff=2)
    items = tuple(
        inbox_item(state.turn, 1, "resigned", link_kind="person", link_id=p, name="N")
        for p in (20, 2)
    )
    assert [i.in_digest for i in file_with_digest(state, items, B)] == [True, False]
    alone = state.evolve(area_owners=())  # nothing automated: no digest to file it in
    assert [i.in_digest for i in file_with_digest(alone, items, B)] == [False, False]
    (digest,) = [i for i in month(resign(state, 20)).log_items if i.template == "digest"]
    assert "Gave notice this month: " in str(dict(digest.params)["body"])


def test_only_owners_seats_and_senior_people_are_key() -> None:
    juniors = company(staff=30)
    assert key_people(juniors, DATA, B) == {2, 3, 4, 5, 6}  # the areas' owners
    seniors = company(staff=30, level="senior")
    assert len(key_people(seniors, DATA, B)) > 5


def test_no_template_repeats_within_two_years() -> None:
    """Playtest 8's filler: the director's own draws over six years of one company."""
    from tst.sim.events.director import direct

    state = company(staff=6)
    seen: dict[str, int] = {}
    drawn = 0
    for _ in range(72):
        out, _ = direct(state, state, RngFactory(11), B, DATA, RICH, 0, ())
        fresh = [e for e in out.events if e.turn == state.turn + 1]
        closed = tuple(replace(e, status="resolved", resolved_turn=e.turn) for e in out.events)
        for e in fresh:
            if e.trigger != "storyline" and e.severity != "critical":
                assert state.turn - seen.get(e.template_id, -100) >= 24, e.template_id
                seen[e.template_id] = state.turn
                drawn += 1
        state = out.evolve(turn=state.turn + 1, events=closed, storylines=())
    assert drawn >= 40  # quiet, but never empty
