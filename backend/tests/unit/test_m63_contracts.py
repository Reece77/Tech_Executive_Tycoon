"""M63 sub-task 5 (docs/formulas.md 68.6): contract talks, M47's deal kind `contract`. The
reservation (HIDDEN) is the deal's zone; the package lowers it; skip is the zone's midpoint;
an agreement sets the salary, the package and the term; a renewal's walk-away costs morale."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.helpers import fresh_game, make_person, with_employee
from tst.loader import load_all
from tst.sim.actions import apply_action
from tst.sim.errors import NegotiationRuleError
from tst.sim.negotiation import deals, engine
from tst.sim.negotiation.config import DEAL_KINDS
from tst.sim.people import contracts as pc
from tst.sim.people.career_phase import careers_month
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


def _staffed(turn: int = 30) -> tuple[GameState, int]:
    state = fresh_game(LOADED)
    pid, ids = state.next_ids.take("person")
    state = replace(state, next_ids=ids)
    state = with_employee(LOADED, state, make_person(LOADED, pid, level="mid"), SALARY)
    state = replace(state, turn=turn)
    state, _ = careers_month(state, RngFactory(5), B, D)
    return state, pid


def _founder(state: GameState) -> int:
    f = state.founder_of(state.player.id)
    assert f is not None
    return f.id


def _deal(state: GameState, **params: object) -> deals.Deal:
    rng = RngFactory(state.save_meta.master_seed)
    return deals.deal_for(state, "contract", params, rng, {}, B, D)  # type: ignore[arg-type]


def test_contract_is_appended_after_licence_out() -> None:
    assert DEAL_KINDS.index("contract") == 11


def test_renewal_comes_due_after_the_default_term() -> None:
    state, pid = _staffed(turn=B.careers.contract.default_term - 1)
    assert not pc.renewal_due(state, pid, B)
    with pytest.raises(NegotiationRuleError, match="renewal"):
        _deal(state, occasion="renewal", person_id=pid)
    state = replace(state, turn=B.careers.contract.default_term)
    assert pc.renewal_due(state, pid, B)
    deal = _deal(state, occasion="renewal", person_id=pid)
    assert deal.ref.zones is not None
    ((aspiration, reservation),) = deal.ref.zones
    assert aspiration > reservation > 0
    assert aspiration == reservation + round(reservation * B.careers.contract.spread)


def test_a_package_lowers_the_reservation() -> None:
    state, pid = _staffed()
    rng = RngFactory(1)
    bare = pc.reservation_share(state, pid, "renewal", pc.Package(), rng, B)
    rich = pc.reservation_share(state, pid, "renewal", pc.Package(50, True, 36), rng, B)
    assert rich < bare


def test_occasions_move_the_reservation() -> None:
    state, pid = _staffed()
    rng = RngFactory(1)
    renewal = pc.reservation_share(state, pid, "renewal", pc.Package(), rng, B)
    raised = pc.reservation_share(state, pid, "raise", pc.Package(), rng, B)
    assert raised == pytest.approx(
        min(B.careers.contract.r_clamp.hi, renewal + B.careers.contract.occasion["raise"])
    )


@settings(max_examples=40, deadline=None)
@given(st.floats(0, 100), st.sampled_from([0, 10, 25, 50]), st.booleans())
def test_reservation_within_its_clamp(morale: float, equity: int, title: bool) -> None:
    state, pid = _staffed()
    ps = state.person_state(pid)
    states = tuple(
        p if p.person_id != pid else replace(p, morale=morale) for p in state.person_states
    )
    state = state.evolve(person_states=states)
    share = pc.reservation_share(
        state, pid, "renewal", pc.Package(equity, title, 24), RngFactory(3), B
    )
    assert ps is not None
    assert B.careers.contract.r_clamp.lo <= share <= B.careers.contract.r_clamp.hi


def test_skip_is_the_midpoint_and_the_reservation_stays_hidden() -> None:
    state, pid = _staffed(turn=B.careers.contract.default_term)
    deal = _deal(state, occasion="renewal", person_id=pid)
    neg = engine.open_negotiation(deal.ref, RngFactory(1), state.turn, 1.0, (), 0, B)
    skipped = engine.skip(neg, B.negotiation)
    # M67r-B (ruling 2): the median rounded to the shown step in the counterpart's favour
    step = engine.step_of(neg.hidden.medians[0], B.negotiation)
    assert skipped.final[0] % step == 0
    assert 0 <= skipped.final[0] - neg.hidden.medians[0] < step
    lo, hi = neg.hidden.reservation[0], neg.hidden.aspiration[0]
    assert lo <= skipped.final[0] <= hi
    for fact in deal.ref.facts:
        assert str(lo) not in fact.replace(",", "")


def test_agreement_sets_salary_term_and_title() -> None:
    state, pid = _staffed(turn=B.careers.contract.default_term)
    deal = _deal(state, occasion="renewal", person_id=pid, title=True, term=36)
    action = deals.agreement(deal, (SALARY + 500_000,), _founder(state), 0.0)
    assert isinstance(action, pc.AgreeContract)
    before = state.employment_of(pid)
    assert before is not None
    state = _apply(state, action)
    e = state.employment_of(pid)
    record = state.careers.record(pid)
    assert e is not None and record is not None
    assert e.salary_cents == SALARY + 500_000
    assert e.level != before.level
    assert record.contract_until == state.turn + 36
    assert not pc.renewal_due(state, pid, B)


def test_a_renewal_walk_away_costs_morale_with_its_reason() -> None:
    state, pid = _staffed(turn=B.careers.contract.default_term)
    deal = _deal(state, occasion="renewal", person_id=pid)
    before = state.person_state(pid).morale
    assert before is not None
    state = _apply(state, deals.walk_away(deal, _founder(state), B))
    after = state.person_state(pid).morale
    assert after == pytest.approx(max(0.0, before - B.careers.contract.walk_morale))
    log = state.careers.reason_log(pid)
    assert log is not None and log.entries[-1].key == "contract_walk"


def test_a_raise_talk_needs_a_request() -> None:
    state, pid = _staffed()
    with pytest.raises(NegotiationRuleError, match="asked for a raise"):
        _deal(state, occasion="raise", person_id=pid)


def test_the_founder_has_no_contract() -> None:
    state, _pid = _staffed(turn=B.careers.contract.default_term)
    with pytest.raises(NegotiationRuleError):
        _deal(state, occasion="renewal", person_id=_founder(state))


def test_bad_packages_are_refused() -> None:
    state, pid = _staffed(turn=B.careers.contract.default_term)
    with pytest.raises(NegotiationRuleError, match="options"):
        _deal(state, occasion="renewal", person_id=pid, equity_bp=7)
    with pytest.raises(NegotiationRuleError, match="term"):
        _deal(state, occasion="renewal", person_id=pid, term=18)
