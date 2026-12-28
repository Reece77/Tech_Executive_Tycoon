"""M77 (formulas.md 71.4): contract clauses in talks, and what each does when a rival comes."""

from __future__ import annotations

import re
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.unit.test_m63_contracts import SALARY, B, D, _apply, _deal, _founder, _staffed
from tst.sim.errors import NegotiationRuleError
from tst.sim.negotiation import deals, engine
from tst.sim.negotiation.actions import WalkAway
from tst.sim.people import clauses as cl
from tst.sim.people.careers import ApproachNote, ContractClauses
from tst.sim.people.careers_config import NoncompeteRule
from tst.sim.rivals.models import PoachApproach
from tst.sim.rivals.poaching import (
    answer_approaches,
    approach_probability,
    join_rivals,
    meets_release,
)
from tst.sim.rng import RngFactory
from tst.sim.state import GameState, with_approach

RNG = RngFactory(3)


def signed(state: GameState, pid: int, **changes: object) -> GameState:
    base = ContractClauses(pid, state.player.id, state.turn, state.turn + 24)
    return cl.put_clauses(state, replace(base, **changes), pid)  # type: ignore[arg-type]


def approached(state: GameState, pid: int, *, offer: int = SALARY * 13 // 10) -> GameState:
    rival = next(c for c in state.companies if not c.is_player)
    state = with_approach(state, PoachApproach(1, rival.id, pid, offer, state.turn - 1))
    note = (ApproachNote(1, True, rival.id, state.turn - 1),)
    return state.evolve(careers=replace(state.careers, notes=note))


def _in_berlin(state: GameState, pid: int) -> GameState:
    """They work from home in Berlin, where the law allows 24 months, half paid."""
    person = replace(state.person(pid), city="berlin")
    return state.evolve(
        people=tuple(person if p.id == pid else p for p in state.people),
        companies=tuple(
            replace(c, work_policy="remote") if c.is_player else c for c in state.companies
        ),
    )


# --- The talk ---------------------------------------------------------------------------------


def test_a_contract_without_clauses_is_unchanged() -> None:
    state, pid = _staffed()
    plain = _deal(state, occasion="renewal", person_id=pid)
    explicit = _deal(
        state,
        occasion="renewal",
        person_id=pid,
        release_pct=0,
        bonus_pct=0,
        noncompete=0,
        notice=1,
        vesting=0,
    )
    assert plain.ref == explicit.ref


@settings(max_examples=60, deadline=None)
@given(
    st.sampled_from(B.careers.clauses.release_pct),
    st.sampled_from(B.careers.clauses.bonus_pct),
    st.sampled_from(B.careers.clauses.noncompete_months),
    st.sampled_from(B.careers.clauses.notice_months),
    st.integers(0, len(B.careers.clauses.vesting) - 1),
    st.sampled_from([0, 25]),
    st.floats(-1, 1),
)
def test_ties_cost_and_the_bonus_pays(
    release: int, bonus: int, nc: int, notice: int, vesting: int, equity: int, tie: float
) -> None:
    loyalty = Fraction(str(round(tie, 3)))
    ask = cl.ratio_part(cl.Terms(release, 0, nc, notice, vesting), equity, Fraction(2), loyalty, B)
    assert ask >= 0
    both = cl.ratio_part(
        cl.Terms(release, bonus, nc, notice, vesting), equity, Fraction(2), loyalty, B
    )
    assert both <= ask
    # a loyal person minds a tie less
    loyal = cl.ratio_part(
        cl.Terms(release, 0, nc, notice, vesting), equity, Fraction(2), Fraction(1), B
    )
    assert loyal <= ask


def test_an_agreement_signs_the_clauses() -> None:
    state, pid = _staffed()
    params = {"release_pct": 150, "bonus_pct": 20, "notice": 3, "term": 36}
    deal = _deal(state, occasion="renewal", person_id=pid, **params)
    neg = engine.open_negotiation(deal.ref, RNG, state.turn, 1.0, (), 0, B)
    terms = engine.skip_terms(neg, B.negotiation)
    after = _apply(state, deals.agreement(deal, terms, _founder(state), deal.ref.terms[0].base))
    c = after.careers.clause_of(pid)
    e = after.employment_of(pid)
    assert c is not None and e is not None
    assert c.release_cents == e.salary_cents * 3 // 2
    assert c.bonus_cents == e.salary_cents // 5
    assert (c.notice_months, c.until_turn) == (3, state.turn + 36)
    assert "release fee of 1.5x salary" in deal.ref.facts[2]
    assert "20% of salary" in deal.ref.facts[2]


@pytest.mark.parametrize(
    ("params", "why"),
    [
        ({"release_pct": 90}, "release fee"),
        ({"noncompete": 5}, "non-compete"),
        ({"notice": 9}, "notice"),
        ({"vesting": 1}, "options in the package"),
    ],
)
def test_only_the_listed_choices(params: dict[str, int], why: str) -> None:
    state, pid = _staffed()
    with pytest.raises(NegotiationRuleError, match=why):
        _deal(state, occasion="renewal", person_id=pid, **params)


# --- The law of the place ----------------------------------------------------------------------


def test_a_non_compete_is_void_in_california() -> None:
    state, pid = _staffed()  # the head office is in San Francisco
    assert cl.allowed_months(state, pid, B, D) == 0
    with pytest.raises(NegotiationRuleError, match="void where they work"):
        _deal(state, occasion="renewal", person_id=pid, noncompete=6)
    # and a clause written elsewhere does nothing once they work there
    assert cl.enforceable(signed(state, pid, noncompete_months=12), pid, B, D) == 0


def test_the_law_is_read_in_the_month_they_leave() -> None:
    rule = NoncompeteRule(place="x", max_months=12, changes=(("2021-10", 0),), source="s")
    assert cl.law_months(rule, 140) == 12  # September 2021
    assert cl.law_months(rule, 141) == 0
    assert cl.law_months(None, 0) == 0
    assert cl.law_months(cl.rule_of("berlin", D), 0) == 24
    assert cl.law_months(cl.rule_of("seattle", D), 209) == 0  # June 2027


def test_every_rule_names_its_source() -> None:
    assert D.noncompete is not None
    assert all(re.search(r"\((R|S|A)\b|\bA\)", r.source) for r in D.noncompete.noncompete)


# --- The release fee -----------------------------------------------------------------------------


def test_a_release_fee_is_met_less_often_the_dearer() -> None:
    state, pid = _staffed()
    state = approached(state, pid)
    a = state.approaches[0]

    def rate(fee: float) -> float:
        s = signed(state, pid, release_cents=round(SALARY * fee))
        return sum(meets_release(s, a, RngFactory(i), B, None) for i in range(400)) / 400

    assert meets_release(state, a, RNG, B, None)  # no fee: nothing to meet
    assert rate(3.0) < rate(1.5) < 0.5
    rich = signed(state, pid, release_cents=SALARY)
    assert not any(meets_release(rich, a, RngFactory(i), B, lambda _: 0) for i in range(50))


def test_a_fee_met_is_paid_to_the_player_and_a_fee_refused_ends_it() -> None:
    state, pid = _staffed()
    fee = SALARY * 3 // 2
    state = signed(approached(state, pid, offer=SALARY * 3), pid, release_cents=fee)
    seen = set()
    for seed in range(60):
        after, logs = answer_approaches(state, RngFactory(seed), B, D, lambda _: 10**14)
        status = after.approaches[0].status
        entries, paid = cl.departure_payments(after, B, D)
        seen.add(status)
        if status == "accepted":
            got = {e.entity_id: e.lines for e in entries}
            assert set(got) == {state.player.id, state.approaches[0].rival_id}
            assert all(sum(line.amount for line in lines) == 0 for lines in got.values())
            cash = [x.amount for x in got[state.player.id] if x.account == "1000_cash"]
            assert cash == [fee] and paid[0].template == "release_fee_met"
        else:
            assert entries == ()
        if status == "lapsed":
            assert [x.template for x in logs] == ["release_fee_refused"]
    assert {"accepted", "lapsed"} <= seen


def test_a_failed_retention_talk_leaves_the_fee_to_meet() -> None:
    state, pid = _staffed()
    state = approached(state, pid)
    walk = WalkAway(_founder(state), "retention", 1, 6, "")
    assert _apply(state, walk).approaches[0].status == "accepted"
    held = signed(state, pid, release_cents=SALARY)
    assert _apply(held, walk).approaches[0].status == "pending"


def test_no_fee_draws_nothing() -> None:
    """A contract without clauses answers exactly as before M77."""
    state, pid = _staffed()
    state = approached(state, pid)
    for seed in range(20):
        one = answer_approaches(state, RngFactory(seed), B, D)
        two = answer_approaches(state, RngFactory(seed), B, D, lambda _: 0)
        assert one == two


# --- The other clauses ----------------------------------------------------------------------------


def test_each_tie_makes_an_offer_less_tempting() -> None:
    state, pid = _staffed()
    state = approached(state, pid)
    a = state.approaches[0]
    plain = approach_probability(state, a, B, data=D)
    bonus = signed(state, pid, bonus_cents=SALARY // 5)
    assert approach_probability(bonus, a, B, data=D) < plain
    paid = signed(state, pid, bonus_cents=SALARY // 5, bonus_paid=True)
    assert approach_probability(paid, a, B, data=D) == plain


def test_notice_delays_leaving_and_a_non_compete_delays_joining() -> None:
    state, pid = _staffed()
    state = _in_berlin(state, pid)
    state = approached(state, pid, offer=SALARY * 3)
    state = signed(state, pid, notice_months=3, noncompete_months=6)
    assert cl.enforceable(state, pid, B, D) == 6
    seed = next(
        i
        for i in range(200)
        if answer_approaches(state, RngFactory(i), B, D)[0].approaches[0].status == "accepted"
    )
    after, _ = answer_approaches(state, RngFactory(seed), B, D)
    left = after.employment_of(pid)
    assert left is not None and left.end_turn == state.turn + 3
    from tst.sim.hiring.phases import end_notices

    gone, _ = end_notices(replace(after, turn=state.turn + 3))
    early = join_rivals(replace(gone, turn=state.turn + 8), B, D)
    late = join_rivals(replace(gone, turn=state.turn + 9), B, D)
    assert (early.approaches[0].status, late.approaches[0].status) == ("accepted", "joined")
    # German law makes the employer pay half their salary while it runs
    entries, logs = cl.departure_payments(after, B, D)
    assert [e.lines[0].amount for e in entries] in ([SALARY // 4], [-SALARY // 4])
    assert [x.template for x in logs] == ["noncompete_starts"]


def test_the_loyalty_bonus_is_paid_once_at_the_terms_end() -> None:
    state, pid = _staffed()
    state = signed(state, pid, bonus_cents=1_000_000, until_turn=state.turn + 2)
    assert cl.leave_factor(state, pid, B) == B.careers.clauses.bonus_leave
    assert cl.bonuses_month(state)[1] == ()
    last = replace(state, turn=state.turn + 1)
    paid, entries, logs = cl.bonuses_month(last)
    assert [e.lines[0].amount for e in entries] in ([1_000_000], [-1_000_000])
    assert logs[0].template == "loyalty_bonus_paid"
    assert cl.bonuses_month(paid)[1] == () and cl.leave_factor(paid, pid, B) == 1.0
    from tst.sim.state import with_employment

    e = last.employment_of(pid)
    assert e is not None
    leaving = with_employment(last, replace(e, status="notice", end_turn=last.turn + 1))
    assert cl.bonuses_month(leaving)[1] == ()


def test_vesting_follows_the_contract() -> None:
    from tst.sim.finance.models import OptionGrant
    from tst.sim.finance.options import schedule_of, vest
    from tst.sim.state import with_grant

    state, pid = _staffed()
    e = state.employment_of(pid)
    assert e is not None
    grant = OptionGrant(
        id=99,
        company_id=1,
        person_id=pid,
        employment_id=e.id,
        granted=4800,
        start_turn=state.turn - 12,
    )
    state = with_grant(state, grant)
    fb = B.finance
    assert schedule_of(state, grant, fb) == (fb.cliff_months, fb.vesting_months)
    longer = signed(state, pid, cliff_months=24, vesting_months=48)
    assert cl.before_cliff(longer, pid, B)
    held = vest(longer, B).grant_for(e.id)
    free = vest(state, B).grant_for(e.id)
    assert held is not None and free is not None
    assert held.vested == 0 < free.vested


def test_a_new_contract_replaces_the_clauses_and_keeps_an_owed_bonus() -> None:
    state, pid = _staffed()
    old = signed(state, pid, release_cents=5, bonus_cents=7, until_turn=state.turn + 3)
    new = cl.sign(old, pid, 1, SALARY, 0, state.turn + 24, cl.Terms(notice=2), B)
    c = new.careers.clause_of(pid)
    assert c is not None
    assert (c.release_cents, c.bonus_cents, c.until_turn) == (0, 7, state.turn + 3)
    settled = signed(state, pid, release_cents=5)
    bare = cl.sign(settled, pid, 1, SALARY, 0, state.turn + 24, cl.Terms(), B)
    assert bare.careers.clause_of(pid) is None


def test_the_release_draw_has_its_own_tag() -> None:
    source = (Path(__file__).resolve().parents[2] / "tst/sim/rivals/poaching.py").read_text()
    assert source.count('"poach", *key') == 1 and "RELEASE_KEY = 2" in source
