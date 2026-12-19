"""M71 sub-task 1: every offer with an expiry, its deadline, and what lapses at Continue
(tst.sim.offers; formulas.md 42.6)."""

from __future__ import annotations

from dataclasses import replace

import tst.sim.actions  # noqa: F401  (the action registry first: fx.cfo imports it)
from tests.helpers import fresh_game, make_person, with_employee
from tst.loader import LoadedData
from tst.sim.finance.models import FundingRound, TermSheet
from tst.sim.mna.models import Deal
from tst.sim.offers import lapsing, open_offers
from tst.sim.people.ambitions import with_careers
from tst.sim.people.careers import CareerRecord, CareersState
from tst.sim.rivals.models import PoachApproach
from tst.sim.state import GameState, with_approach, with_deal, with_round, with_term_sheet
from tst.sim.whatnext import what_next

PERSON = 2


def _game(loaded: LoadedData) -> GameState:
    state = fresh_game(loaded)
    return with_employee(loaded, state, make_person(loaded, PERSON), 12_000_000)


def _rival(state: GameState) -> int:
    return min(c.id for c in state.rivals())


def test_term_sheets_last_until_the_rounds_last_month(loaded: LoadedData) -> None:
    state = _game(loaded)
    t = state.turn
    state = with_round(
        state,
        FundingRound(1, 1, "seed", "open", 200_000_000, opened_turn=t - 1, expires_turn=t + 1),
    )
    state = with_term_sheet(
        state, TermSheet(1, 1, "first_round", 800_000_000, 150_000_000, "offered", t - 1, t + 1)
    )
    (offer,) = open_offers(state, loaded.balance)
    assert (offer.kind, offer.last_turn, offer.link_id) == ("term_sheets", t + 1, 1)
    assert not lapsing(state, loaded.balance)
    assert offer.lapses_now(t + 1) and offer.deadline_text(t + 1).startswith("it lapses")


def test_an_approach_lapses_at_the_next_continue_and_an_untold_one_is_not_listed(
    loaded: LoadedData,
) -> None:
    state = _game(loaded)
    t = state.turn
    state = with_approach(state, PoachApproach(1, _rival(state), PERSON, 15_000_000, t - 1))
    (offer,) = lapsing(state, loaded.balance)
    assert (offer.kind, offer.link_kind, offer.link_id) == ("approach", "person", PERSON)
    # the approached person must still work here
    gone = replace(state, approaches=(replace(state.approaches[0], person_id=999),))
    assert open_offers(gone, loaded.balance) == ()


def test_a_raise_request_lapses_after_its_wait(loaded: LoadedData) -> None:
    state = _game(loaded)
    t = state.turn
    record = CareerRecord(
        person_id=PERSON,
        company_id=1,
        ambitions=("money",),
        drawn_turn=t - 1,
        level="mid",
        level_since=t - 1,
        ca_mark=10.0,
        mark_turn=t - 1,
        joined_turn=t - 1,
        raise_asked_turn=t - 1,
    )
    state = with_careers(state, CareersState(records=(record,)))
    (offer,) = open_offers(state, loaded.balance)
    wait = loaded.balance.careers.raise_request.wait_months
    assert (offer.kind, offer.last_turn) == ("raise_request", t - 1 + wait - 1)


def test_a_blocked_deal_waits_and_what_next_puts_offers_after_the_risk(
    loaded: LoadedData,
) -> None:
    state = _game(loaded)
    t = state.turn
    state = with_deal(state, Deal(1, 1, _rival(state), 10**10, 1.0, t - 1, status="blocked"))
    state = with_approach(state, PoachApproach(1, _rival(state), PERSON, 15_000_000, t - 1))
    offers = open_offers(state, loaded.balance)
    assert [o.kind for o in offers] == ["approach", "deal"]  # a deadline first, waiting last
    assert offers[1].deadline_text(t) == "it waits for your answer"
    items = what_next(state, 10**12, loaded.balance, loaded.game_data)
    keys = [i.key for i in items]
    assert keys[:2] == ["offer", "offer"]
    assert items[0].text.endswith("it lapses when you press Continue.")
