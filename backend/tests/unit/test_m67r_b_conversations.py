"""M67r-B sub-task 5, engine side: the widened reply validator (review 11 item 31), ruling 6's
expired contracts (item 38), Skip's pay floor, the agreement's energy, and a raise request
answered by a plain raise (item 18)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.helpers import fresh_game, make_person, with_employee
from tst.api.org_views import morale_breakdown
from tst.conversations.classifier import reply_ok
from tst.loader import load_all
from tst.sim.actions import apply_action
from tst.sim.actions.org import GiveRaise
from tst.sim.errors import InsufficientEnergyError
from tst.sim.negotiation import deals, engine
from tst.sim.org.morale import morale_terms
from tst.sim.org.rules import org_view
from tst.sim.people import contracts as pc
from tst.sim.people.ambitions import put_record
from tst.sim.people.career_phase import careers_month
from tst.sim.rng import RngFactory
from tst.sim.state import GameState

LOADED = load_all(Path(__file__).resolve().parents[2] / "data")
B, D = LOADED.balance, LOADED.game_data
SALARY = 10_000_000
RICH = {(1, "1000_cash", "USD"): 10**14}

# --- The reply validator (item 31) ------------------------------------------------------------

ALLOWED = ["Our offer is $95,000 a year for 24 months.", "They earn $90,000 a year now."]


@pytest.mark.parametrize(
    ("reply", "outcome"),
    [
        ("Done deal.", "open"),
        ("Sold!", "open"),
        ("Sold.", "open"),
        ("I quit.", "open"),
        ("Fine, I resign.", "open"),
        ("Make it ten grand more and we're close.", "open"),
        ("£95,000 works for me.", "open"),
        ("€95,000 works for me.", "open"),
        ("I'd want ninety-five thousand.", "open"),
        ("Give me fifty quid more.", "open"),
        ("That's a lot of dollars to leave on the table.", "open"),
        ("I'd stay three more years for that.", "open"),
        ("Double it and we talk.", "open"),
        ("Done deal, see you Monday.", "walked"),
        ("I quit.", "agreed"),
    ],
)
def test_a_reply_claiming_or_pricing_in_words_is_refused(reply: str, outcome: str) -> None:
    assert reply_ok(reply, ALLOWED, 40, outcome=outcome) is None  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("reply", "outcome"),
    [
        ("$95,000 a year is closer, but I need more.", "open"),
        ("I can live with $95,000 a year.", "agreed"),
        ("Done deal.", "agreed"),
        ("Then I'm walking away.", "walked"),
        ("Let's keep talking; the 24 months suit me.", "open"),
        ("I earn $90,000 a year now, as you know.", "open"),
    ],
)
def test_a_plain_reply_within_what_it_was_given_passes(reply: str, outcome: str) -> None:
    assert reply_ok(reply, ALLOWED, 40, outcome=outcome) == reply  # type: ignore[arg-type]


# --- Contracts --------------------------------------------------------------------------------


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


def _staffed(turn: int = 30, salary: int = SALARY) -> tuple[GameState, int]:
    state = fresh_game(LOADED)
    pid, ids = state.next_ids.take("person")
    state = replace(state, next_ids=ids)
    state = with_employee(LOADED, state, make_person(LOADED, pid, level="mid"), salary)
    state = replace(state, turn=turn)
    state, _ = careers_month(state, RngFactory(5), B, D)
    return state, pid


def _due(state: GameState, pid: int, months_ago: int) -> GameState:
    r = state.careers.record(pid)
    assert r is not None
    return put_record(state, replace(r, contract_until=state.turn - months_ago))


def _founder(state: GameState) -> int:
    f = state.founder_of(state.player.id)
    assert f is not None
    return f.id


def _terms(state: GameState, pid: int) -> object:
    e = state.employment_of(pid)
    assert e is not None
    return morale_terms(state, org_view(state, e.company_id), e, B, D, 10**9, 10**9)


@pytest.mark.parametrize("months", [0, 1, 3, 6, 9, 30])
def test_an_overdue_contract_costs_a_point_a_month_to_six(months: int) -> None:
    """Ruling 6: an expired contract rolls on at current pay; each overdue month costs
    overdue_morale (1) a month, to overdue_morale_max (6)."""
    state, pid = _staffed()
    state = _due(state, pid, months)
    cfg = B.careers.contract
    assert cfg.overdue_morale == 1.0 and cfg.overdue_morale_max == 6.0
    assert pc.months_overdue(state, pid, B) == months
    terms = _terms(state, pid)
    assert terms.overdue == -min(months * 1.0, 6.0)  # type: ignore[attr-defined]
    fresh = _terms(_due(state, pid, -12), pid)  # twelve months still to run
    assert terms.target == pytest.approx(  # type: ignore[attr-defined]
        fresh.target + terms.overdue  # type: ignore[attr-defined]
    )
    factor = pc.overdue_leave_factor(state, pid, B)
    assert factor == pytest.approx(1 + cfg.overdue_leave * min(months, 6))


def test_the_morale_page_names_an_overdue_contract() -> None:
    state, pid = _staffed()
    state = _due(state, pid, 4)
    page = morale_breakdown(state, state.player.id, pid, LOADED, 10**9, 0)
    term = next(t for t in page.terms if t.key == "overdue")
    assert term.label == "Contract ran out" and term.value == -4.0
    assert pc.renewal_due(state, pid, B)


@settings(max_examples=25, deadline=None)
@given(
    salary=st.integers(1_000_00, 50_000_000_00),
    attempt=st.integers(0, 3),
    occasion=st.sampled_from(["renewal", "raise"]),
)
def test_skip_never_cuts_pay(salary: int, attempt: int, occasion: str) -> None:
    """Ruling 6: a renewal or raise can't cut pay below current unless the person agrees to
    it in the talk, so Skip never does, however high their pay is against the market."""
    state, pid = _staffed(salary=salary)
    state = _due(state, pid, 0)
    if occasion == "raise":
        r = state.careers.record(pid)
        assert r is not None
        state = put_record(state, replace(r, raise_asked_turn=state.turn))
    rng = RngFactory(state.save_meta.master_seed)
    deal = deals.deal_for(
        state, "contract", {"occasion": occasion, "person_id": pid}, rng, {}, B, D
    )
    neg = engine.open_negotiation(deal.ref, rng, state.turn, 1.0, (), 0, B, attempt=attempt)
    (skipped,) = engine.skip_terms(neg, B.negotiation)
    assert skipped >= salary


def test_the_agreements_energy_is_a_raise_and_a_promotion_or_an_offer() -> None:
    state, _pid = _staffed()
    cost = B.founder.energy_cost
    assert pc.agreement_energy(state, {"occasion": "renewal"}, B) == cost["give_raise"]
    assert pc.agreement_energy(state, {"occasion": "raise", "title": True}, B) == (
        cost["give_raise"] + cost["promote"]
    )
    assert pc.agreement_energy(state, {"occasion": "hire"}, B) == cost["offer"]
    founder = _founder(state)
    low = replace(
        state,
        person_states=tuple(
            replace(p, energy=cost["give_raise"] - 1) if p.person_id == founder else p
            for p in state.person_states
        ),
    )
    with pytest.raises(InsufficientEnergyError, match="energy"):
        pc.check_agreement_energy(low, founder, {"occasion": "renewal"}, B)
    pc.check_agreement_energy(state, founder, {"occasion": "renewal"}, B)


def test_a_raise_that_meets_the_request_answers_it_and_a_small_one_does_not() -> None:
    """Review 11 F20: answering a raise request with an ordinary raise left it open, so it
    lapsed as ignored."""
    state, pid = _staffed(salary=1_000_00)
    r = state.careers.record(pid)
    assert r is not None
    state = put_record(state, replace(r, raise_asked_turn=state.turn))
    small = _apply(state, GiveRaise(_founder(state), pid, 1_001_00))
    record = small.careers.record(pid)
    assert record is not None and record.raise_asked_turn == state.turn
    met = _apply(state, GiveRaise(_founder(state), pid, 100_000_000_00))
    record = met.careers.record(pid)
    assert record is not None and record.raise_asked_turn is None
    e = met.employment_of(pid)
    assert e is not None and e.salary_cents == 100_000_000_00
