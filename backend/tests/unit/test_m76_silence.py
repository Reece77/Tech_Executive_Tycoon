"""M76: playtest 8's long-run failure (card 13), reproduced before it was fixed (review 12
ruling 8). In a 15-year campaign all five delegates resigned, automation stopped, "Your month"
froze at the last delegated month and staff fell from 41 to 18 with nothing said, while Holiday
stopped six times for single resignations. Each symptom is one test here (formulas.md 70)."""

from __future__ import annotations

from dataclasses import replace

import pytest

import tst.sim.actions  # noqa: F401  (the action registry first)
from tests.conftest import DATA_DIR
from tests.helpers import fresh_game, make_person, with_employee
from tst.loader import load_all
from tst.sim.alerts import alerts, observe, start_watch
from tst.sim.automation.models import AreaOwner
from tst.sim.data_models import Balance
from tst.sim.decisions import Decisions
from tst.sim.events.triggers import crisis_hits
from tst.sim.ledger import CASH, USD
from tst.sim.rng import RngFactory
from tst.sim.state import (
    GameState,
    reach_stage,
    with_area_owner,
    with_company,
    with_employment,
)
from tst.sim.turn import TurnResult, advance_turn
from tst.sim.whatnext import what_next

LOADED = load_all(DATA_DIR)
B: Balance = LOADED.balance
RICH = 10**11
DELEGATES = {
    2: ("recruiter", "hiring"),
    3: ("finance_manager", "treasury"),
    4: ("marketing_manager", "marketing"),
    5: ("product_manager", "products"),
    6: ("engineering_manager", "engineering"),
}


def company(staff: int = 0, level: str = "junior") -> GameState:
    """Five senior delegates, each running an area, and `staff` others."""
    state = with_company(fresh_game(LOADED), reach_stage(fresh_game(LOADED).player, 3, 0))
    for pid, (role, area) in DELEGATES.items():
        state = with_employee(LOADED, state, make_person(LOADED, pid, role, "senior"), 12_000_000)
        state = with_area_owner(state, AreaOwner(1, area, pid, 5_000_000, 0, state.turn))
    for pid in range(20, 20 + staff):
        state = with_employee(
            LOADED, state, make_person(LOADED, pid, "software_engineer", level), 9_000_000
        )
    return state


def resign(state: GameState, *people: int) -> GameState:
    for pid in people:
        e = state.employment_of(pid)
        assert e is not None
        state = with_employment(
            state, replace(e, status="notice", end_turn=state.turn + 1, end_reason="resigned")
        )
    return state


def month(state: GameState) -> TurnResult:
    return advance_turn(
        state, Decisions(), RngFactory(1), B, LOADED.game_data, {(1, CASH, USD): RICH}
    )


@pytest.mark.xfail(strict=True, reason="fixed by M76 sub-task 3")
def test_an_area_whose_delegate_left_is_said_until_it_has_an_owner() -> None:
    """Symptom 1: What next never covered an area whose delegate had left."""
    out = month(resign(company(), *DELEGATES)).new_state
    later = month(month(out).new_state).new_state  # still ownerless two months on
    for state in (out, later):
        said = [i for i in what_next(state, RICH, B, LOADED.game_data) if i.key == "no_owner"]
        text = " ".join(i.text for i in said)
        for label in ("Hiring", "Treasury", "Marketing"):
            assert label in text, (state.turn, said)


@pytest.mark.xfail(strict=True, reason="fixed by M76 sub-task 3")
def test_the_digest_goes_on_after_the_last_delegate_leaves() -> None:
    """Symptom 2: "Your month" stayed at the last delegated month for years."""
    state = month(resign(company(), *DELEGATES)).new_state
    result = month(state)
    digests = [i for i in result.log_items if i.template == "digest"]
    assert len(digests) == 1
    body = str(dict(digests[0].params)["body"])
    assert body.startswith("Hiring ran with no owner")


@pytest.mark.xfail(strict=True, reason="fixed by M76 sub-task 4")
def test_a_run_stops_when_an_area_is_left_without_an_owner() -> None:
    """Symptom 3: Holiday and Until needed ran on through automation that had stopped."""
    state = company()
    watch = start_watch(alerts(state, RICH, B, LOADED.game_data), len(state.staff(1)), B)
    after = month(resign(state, 2)).new_state
    _, stop = observe(watch, alerts(after, RICH, B, LOADED.game_data), len(after.staff(1)), B)
    assert stop is not None and "Hiring" in stop.text


@pytest.mark.xfail(strict=True, reason="fixed by M76 sub-task 4")
def test_a_slow_fall_in_headcount_is_an_alert_even_across_short_runs() -> None:
    """Symptom 4: 41 to 18 in small steps. Every run began anew from the headcount it found,
    so no single one saw a quarter of the staff go."""
    state = company(staff=36)
    keys: set[str] = set()
    for step in range(6):  # two leave each month: 42 people to 30 in six months, 29%
        state = month(resign(state, 20 + 2 * step, 21 + 2 * step)).new_state
        keys |= {a.key for a in alerts(state, RICH, B, LOADED.game_data)}
    assert any(k.startswith("headcount_fall") for k in keys), keys


@pytest.mark.xfail(strict=True, reason="fixed by M76 sub-task 4")
def test_a_single_junior_resignation_is_no_critical_event() -> None:
    """Symptom 5: six Critical-only stops, all for one person resigning."""
    state = company(staff=1)
    everyone = B.events.crisis.model_copy(
        update={"key_exit_top_fraction": 1.0}
    )  # so 20 counts as "key"
    b = B.model_copy(update={"events": B.events.model_copy(update={"crisis": everyone})})
    gen = RngFactory(1).stream(state.turn, "events", 1)
    hits = crisis_hits(resign(state, 20), gen, b, LOADED.game_data)
    assert [h for h in hits if h.trigger == "key_exit"] == []
    hits = crisis_hits(resign(state, 6), gen, b, LOADED.game_data)
    assert len([h for h in hits if h.trigger == "key_exit"]) == 1  # a delegate still is
