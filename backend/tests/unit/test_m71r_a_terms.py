"""M71r-A sub-task 4 (review 12 items 6-10, playtest 7): negotiated terms are what's applied,
and people, poaching and talks behave as the playtest expected. Each test reproduces its bug
(ruling 8): it failed on `main` before the fix."""

from __future__ import annotations

from dataclasses import replace

import pytest

from tst.balance import m22
from tst.balance.game import Game, start_game
from tst.sim.actions.commodities import SignOfftake
from tst.sim.calendar import ym_to_turn
from tst.sim.commodities import offtake
from tst.sim.ledger import CASH, USD
from tst.sim.rng import RngFactory
from tst.sim.state import with_person_state

RICH = 10**13


def _game(ym: tuple[int, int] = (2016, 1)) -> Game:
    g = start_game(m22.loaded(), 1, "funded_spinout")
    g.state = replace(g.state, turn=ym_to_turn(*ym))
    g.balances[(1, CASH, USD)] = g.balances.get((1, CASH, USD), 0) + RICH
    g.state = with_person_state(g.state, replace(g.state.person_state(g.founder_id), energy=100))
    return g


# --- Item 6: an agreed offtake pays the agreed price (playtest 7 bug 3) ----------------------


def test_an_agreed_offtake_pays_the_agreed_price() -> None:
    """Agreed at 95% of the quote: each month pays 95% of spot (inside the moved collar), not
    spot. On `main` the collar moved but the month paid spot (`pays 12,700`, 100%)."""
    lg = m22.loaded()
    b, d = lg.balance, lg.game_data
    g = _game()
    assert g.act(SignOfftake(g.founder_id, "copper", "freeport", 5, 1_200.0, 0.0, price_bp=9_500))
    deal = g.state.commodity_deals[-1]
    assert deal.price_bp == 9_500
    g.turn()
    deal = next(x for x in g.state.commodity_deals if x.id == deal.id)
    spot = offtake.spot_price(g.state, "copper", d, b)
    assert deal.price_for(spot) == pytest.approx(min(deal.ceiling, max(deal.floor, spot * 0.95)))
    assert deal.last_price < spot or deal.last_price == deal.floor
    quoted = offtake.offtake_quote(g.state, "copper", "freeport", 5, 1_200.0, 0.0, b, d)
    assert deal.price_for(quoted.price) == pytest.approx(quoted.price * 0.95)


# --- Item 6: an allied acquisition opens its deal (R12-13) -----------------------------------


def _allied(score: float) -> tuple[Game, int]:
    """A 2027 game with cash, and a private rival the player is related to by `score`."""
    from tst.sim.rivals.strategy.models import Relation

    g = start_game(m22.loaded(), 3)
    g.state = replace(g.state, turn=ym_to_turn(2027, 1))
    g.balances[(1, CASH, USD)] = g.balances.get((1, CASH, USD), 0) + RICH
    g.state = with_person_state(g.state, replace(g.state.person_state(g.founder_id), energy=100))
    lg = m22.loaded()
    from tst.sim.mna import valuation

    target = next(
        c.id
        for c in sorted(g.state.rivals(), key=lambda c: c.id)
        if not valuation.is_listed(g.state, c.id, lg.game_data)
    )
    lo, hi = sorted((target, g.state.player.id))
    st = g.state.rival_strategy
    g.state = g.state.evolve(
        rival_strategy=replace(st, relations=(*st.relations, Relation(lo, hi, score)))
    )
    return g, target


def _talk_reservation(g: Game, target: int) -> int:
    from tst.sim.negotiation import deals
    from tst.sim.rng import RngFactory

    lg = m22.loaded()
    deal = deals.deal_for(
        g.state,
        "acquisition",
        {"target_id": target},
        RngFactory(3),
        g.balances,
        lg.balance,
        lg.game_data,
    )
    assert deal.ref.zones is not None
    return deal.ref.zones[0][1]


def test_an_allied_acquisition_agreed_in_talks_opens_its_deal() -> None:
    """An ally's talk accepts up to relations.negotiation below the engine's reservation; the
    agreed price now opens the deal. On `main` the bid was only countered: the talk said agreed
    and no deal opened."""
    from tst.sim.mna import deals as md
    from tst.sim.negotiation.actions import AgreeAcquisition

    g, target = _allied(90.0)
    lg = m22.loaded()
    price = _talk_reservation(g, target)
    engine = md.reservation_cents(g.state, target, g.balances, lg.balance, lg.game_data)
    assert price < engine  # the ally's discount: the bug's precondition
    assert g.act(AgreeAcquisition(g.founder_id, target, price, mode="brand")), dict(g.refused)
    assert md.open_deal(g.state, target) is not None


def test_an_agreed_bid_the_target_refuses_is_an_error() -> None:
    """A talk never closes as agreed while no deal opens: the action is refused (the service
    reports it and writes nothing)."""
    from tst.sim.actions import apply_action
    from tst.sim.errors import NegotiationRuleError
    from tst.sim.mna import deals as md
    from tst.sim.negotiation.actions import AgreeAcquisition
    from tst.sim.rng import RngFactory

    g, target = _allied(90.0)
    lg = m22.loaded()
    price = _talk_reservation(g, target) // 2
    action = AgreeAcquisition(g.founder_id, target, price, mode="brand")
    with pytest.raises(NegotiationRuleError, match="not accepted"):
        apply_action(g.state, action, RngFactory(3), lg.balance, lg.game_data, g.balances, seq=1)
    assert md.open_deal(g.state, target) is None


# --- Item 7: poaching (playtest 7 bugs 5 and 6, card 5) -----------------------------------------


@pytest.mark.parametrize("ym", [(2001, 6), (2026, 8)])
def test_a_rivals_poach_offer_sits_above_the_targets_pay(ym: tuple[int, int]) -> None:
    """Playtest 7 bug 5: "Stackwise has offered Taylor Gonzalez $105,120 (they earn $150,000)".
    The offer is now above current pay by the rival's appetite (and never below the market)."""
    from tests.helpers import make_person, with_employee
    from tst.sim.rivals.decisions import approach
    from tst.sim.rivals.strategy.archetypes import poach_appetite

    lg = m22.loaded()
    b, d = lg.balance, lg.game_data
    g = start_game(lg, 1)
    state = replace(g.state, turn=ym_to_turn(*ym))
    pid, ids = state.next_ids.take("person")
    state = with_employee(lg, state.evolve(next_ids=ids), make_person(lg, pid), 15_000_000)
    rival = next(c for c in sorted(state.rivals(), key=lambda c: c.id))
    after = approach(state, rival, pid, b, d)
    offer = after.approaches[-1].offer_cents
    appetite = poach_appetite(state, rival, b, d)
    assert offer > 15_000_000
    assert offer == round(15_000_000 * (1 + b.rivals.poach.pay_premium * appetite))


def test_poach_from_a_rival_never_brings_its_ceo_into_an_engineer_seat() -> None:
    """Playtest 7 bug 6: "Poach from Salesforce" with no engineer there fell back to anyone,
    and delivered Salesforce's CEO as a senior engineer. Now the role, else its product
    function, and never the CEO or an executive."""
    from tst.sim.hiring.models import Search
    from tst.sim.press.names import rival_ceo_id
    from tst.sim.rivals.poaching import poach_batch

    lg = m22.loaded()
    b, d = lg.balance, lg.game_data
    g = start_game(lg, 1)
    state = replace(g.state, turn=ym_to_turn(2019, 1))
    rival = next(c for c in sorted(state.rivals(), key=lambda c: c.id) if state.staff(c.id))
    ceo = rival_ceo_id(state, rival.id)
    role = "software_engineer"
    # the rival without anyone in the role: its staff all moved to the CEO's role but one
    state = state.evolve(
        employments=tuple(
            replace(e, role="sales_manager") if e.company_id == rival.id and e.role == role else e
            for e in state.employments
        )
    )
    search = Search(1, state.player.id, role, "poach", g.founder_id, state.turn, rival_id=rival.id)
    for seed in range(8):
        gen = RngFactory(seed).stream(state.turn, "actions", 1)
        after, _ = poach_batch(state, search, gen, b, d)
        picked = {c.person_id for c in after.candidates if c.search_id == 1}
        assert ceo not in picked
        builders = {
            e.person_id
            for e in state.staff(rival.id)
            if d.role(e.role).product_function == d.role(role).product_function
        }
        assert picked <= builders


def test_the_counter_talk_shows_the_rivals_offer_in_the_persons_own_voice() -> None:
    """Playtest 7 card 5: "The counter talk is blind: it never shows the rival's offer. Eric
    speaks as 'us … our position'." The opening names the rival and its told band, and the
    person speaks for themselves."""
    from simcore.kernel.money import format_money

    from tests.unit.test_m67r_b_hidden import B, _approached, _deal, _opened, _staffed
    from tst.conversations import templates
    from tst.conversations.view import public
    from tst.sim.negotiation.deals import offer_band

    state, pid = _staffed()
    state = _approached(state, pid, 13_456_789)
    rival = state.company(state.approaches[0].rival_id).name
    lo, hi = offer_band(13_456_789)
    band = f"{format_money(lo)} to {format_money(hi)}"
    for kind, params in (
        ("contract", {"occasion": "counter", "approach_id": 1}),
        ("retention", {"approach_id": 1}),
    ):
        ref = _deal(state, kind, **params).ref
        assert any(rival in f and band in f for f in ref.facts), ref.facts
        line = templates.opening_line(public(_opened(ref, state), B.negotiation))
        assert rival in line and band in line, line
        assert " us" not in line and "Our" not in line and "My position" in line


# --- Item 8: people (playtest 7 bugs 7, 8 and 9, card 4) ---------------------------------------


def test_a_one_to_one_is_in_the_persons_voice_and_varies_by_person() -> None:
    """Playtest 7 bug 7: every employee answered "That's good to hear", and the employee was
    shown asking the founder's questions ("Grace Nguyen: How are things going for you,
    Grace?"). The person's lines now say how they are and what they want, from what the
    company sees (shown morale, stated wishes), and their reactions vary by person and answer."""
    from tests.unit.test_m67r_b_hidden import B, D, _staffed
    from tst.conversations.talk_view import REACTIONS, reaction_words
    from tst.sim.people.ambitions import put_record
    from tst.sim.talks.opening import open_one_to_one

    state, pid = _staffed()
    record = state.careers.record(pid)
    assert record is not None
    first = state.person(pid).first_name
    lines = {}
    for stated, morale in (((), 80), (("money",), 35)):
        s = put_record(state, replace(record, stated=stated, stated_turn=state.turn))
        talk = open_one_to_one(s, pid, RngFactory(1), B, D, morale_shown=morale)
        lines[stated] = [q.question for q in talk.questions[:2]]
        for q in lines[stated]:
            assert first not in q and "How are things going" not in q, q  # not the founder's
            assert "you" not in q.split()[:3], q
    assert lines[()] != lines[("money",)]
    assert "pay" in " ".join(lines[("money",)])  # the stated wish, in their words
    words = {reaction_words("one_to_one", "pleased", who, n) for who in (1, 2) for n in (0, 1)}
    assert len(words) > 1 and REACTIONS["pleased"] not in words


def test_a_broken_raise_promise_is_the_one_the_talk_made() -> None:
    """Playtest 7 bug 8: the talk offered a raise and promised "$132,000 within 6 months"; the
    promise judged was "$138,600": the talk's own raise landed first and the promise was
    recomputed on the new pay. The stored promise is now the offer's words."""
    from tests.unit.test_m67r_b_hidden import B, D, _staffed
    from tst.sim.actions import apply_action
    from tst.sim.people.ambitions import put_record
    from tst.sim.people.person_offers import person_offer
    from tst.sim.talks.actions import TalkOutcome

    state, pid = _staffed()
    record = state.careers.record(pid)
    assert record is not None
    state = put_record(state, replace(record, stated=("money",), stated_turn=state.turn))
    offer = person_offer(state, pid, B, D)
    assert offer is not None and offer.kind == "raise"
    pay = state.employment_of(pid).salary_cents  # type: ignore[union-attr]
    founder = state.founder_of(state.player.id)
    assert founder is not None
    out = apply_action(
        state,
        TalkOutcome(
            founder.id,
            "one_to_one",
            state.turn,
            "person",
            pid,
            person_id=pid,
            raise_salary_cents=round(pay * (1 + B.talks.one_to_one.raise_share)),
            promise=("raise", None, pid, offer.months),
        ),
        RngFactory(1),
        B,
        D,
        {},
        seq=1,
    )
    (promise,) = [p for p in out.new_state.promises if p.kind == "raise"]
    from simcore.kernel.money import format_money

    assert format_money(promise.baseline) in offer.words
    assert promise.deadline_turn == state.turn + offer.months


def test_promote_and_raise_proposes_a_raise_not_a_cut() -> None:
    """Playtest 7 bug 9: promoting Grace ($120k) proposed the senior market rate, $100,740,
    "Down 10.05%". The proposal is now promote_raise over today's pay, at least the market."""
    from tests.unit.test_m67r_b_hidden import LOADED, B, _staffed
    from tst.api.org_views import pay_preview
    from tst.sim.actions.org import Promote

    state, pid = _staffed()
    e = state.employment_of(pid)
    assert e is not None
    founder = state.founder_of(state.player.id)
    assert founder is not None
    for pay in (e.salary_cents, 40_000_000):  # at the market, and far above it
        s = state.evolve(
            employments=tuple(
                replace(x, salary_cents=pay) if x.person_id == pid else x for x in state.employments
            )
        )
        pv = pay_preview(s, Promote(founder.id, pid), LOADED)
        assert pv.allowed, pv.problem
        assert pv.proposed_salary_cents >= round(pay * (1 + B.org.promote_raise))
        assert pv.proposed_salary_cents >= pv.new_market_rate_cents


# --- Item 9: an overdue contract raises the leaving chance (R12-09, review 11 #38) ------------


def test_an_overdue_contract_raises_the_leaving_chance(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ruling 6: the resignation chance x overdue_leave_factor. On `main` the factor had no
    caller: an overdue contract cost morale only."""
    from tests.unit.test_m67r_b_hidden import B, D, _staffed
    from tst.sim.hiring import phases
    from tst.sim.people.ambitions import put_record
    from tst.sim.people.contracts import overdue_leave_factor

    state, pid = _staffed()
    record = state.careers.record(pid)
    assert record is not None
    chances: dict[str, list[float]] = {}

    def run(label: str, until: int) -> None:
        """The month's resignation chances, the base chance fixed (an overdue contract's
        morale cost would move it too): only the leave factor differs."""
        s = put_record(state, replace(record, contract_until=until))
        seen: list[float] = []
        real = phases.roll_succeeds

        def roll(r: int, chance: float) -> bool:
            seen.append(chance)
            return real(r, chance)

        monkeypatch.setattr(phases, "roll_succeeds", roll)
        monkeypatch.setattr(phases, "resignation_bp", lambda *_a, **_k: 100)
        phases.morale_and_departures(s, RngFactory(5), B, D, {}, {})
        monkeypatch.undo()
        chances[label] = sorted(seen)
        if label == "overdue":
            assert overdue_leave_factor(s, pid, B) > 1.0

    run("current", state.turn + 12)
    run("overdue", state.turn - 3)
    moved = set(chances["overdue"]) - set(chances["current"])
    factor = 1 + B.careers.contract.overdue_leave * 3
    assert len(moved) == 1 and next(iter(moved)) == pytest.approx(100 * factor), chances


def test_the_emergency_recruiter_costs_a_share_of_the_leavers_pay_not_of_cash() -> None:
    """Item 10 (Playtest 7: "Austin Miller is leaving", option C at $761,567,903): the
    recruiter's cost follows the leaver's salary, and the same at any company cash."""
    from tests.unit.test_m10b_crises import _resign
    from tests.unit.test_m10b_crises import _staffed as crisis_staff
    from tests.unit.test_m67r_b_hidden import LOADED, B, D
    from tst.events.drafts import template_draft
    from tst.sim.events.director import direct
    from tst.sim.events.triggers import key_people

    state = crisis_staff(LOADED, level="senior")
    star = min(key_people(state, LOADED.game_data, B))
    state = _resign(state, star)
    job = state.employment_of(star)
    assert job is not None
    template = next(t for t in D.event_templates if t.id == "key_exit_crisis")
    costs = []
    for cash in (10**9, 10**11):  # $10M and $1B of cash
        out, _ = direct(state, state, RngFactory(1), B, D, cash, 0, ())
        (event,) = [e for e in out.events if e.severity == "critical"]
        draft = template_draft(out, event, template, B, D)
        (c,) = [c for c in draft["choices"] if c["key"] == "C"]
        (cost,) = [e["value"] for e in c["effects"] if e["type"] == "cash_delta"]
        costs.append(round(-cost * 100))
    assert costs[0] == costs[1]
    # 0.4 of the critical cap (10% of the base) of 7.5 salaries: 0.3 of a year's pay.
    assert costs[0] == pytest.approx(job.salary_cents * 0.3, rel=1e-6)
