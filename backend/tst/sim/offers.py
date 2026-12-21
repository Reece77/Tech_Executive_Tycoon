"""Offers that wait for the player and lapse unanswered (M71 sub-task 1, formulas.md 42.6).

Playtest 7 (P1): a bridge lapsed into bankruptcy, and term sheets lapsed twice, without
reaching Needs you or What next. This lists every open offer with a deadline the player can
see, from the month it arrives:

- a priced round's term sheets (lapse at the Continue of the round's last month, 14.5);
- a bridge from existing investors (its last month to accept, 14.7);
- a rival's approach to one of the player's people that the person told of (answered at the
  next Continue, 15.6 and 68.7);
- a raise request (lapses `raise_request.wait_months` after it was made, 68.3);
- an agreed deal blocked by antitrust, waiting for a remedy (no deadline: it waits, 28.4).

`last_turn` is the last month the offer can be answered: at that month's Continue it lapses,
so `lapses_now` is what Continue warns of. Pure and read-only; it uses only what the inbox
already told the player (an untold approach is left out).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from tst.sim.calendar import format_turn
from tst.sim.data_models import Balance
from tst.sim.finance.models import SERIES_LABELS
from tst.sim.state import GameState

type OfferKind = Literal["term_sheets", "bridge", "approach", "raise_request", "deal"]

# The inbox templates that announce each kind (Needs you keeps them while the offer is open).
TEMPLATES: dict[OfferKind, str] = {
    "term_sheets": "term_sheets_arrived",
    "bridge": "bridge_offered",
    "approach": "rival_approach",
    "raise_request": "raise_request",
    "deal": "deal_update",
}


@dataclass(frozen=True, slots=True)
class Offer:
    kind: OfferKind
    text: str  # what it is, without the deadline
    arrived_turn: int  # the month its inbox item was written
    last_turn: int | None  # the last month it can be answered; None: it waits
    link_kind: str  # "fundraising" | "person" | "deals"
    link_id: int | None  # the inbox item's link id (round, safe, person); None: any

    @property
    def template(self) -> str:
        return TEMPLATES[self.kind]

    def lapses_now(self, turn: int) -> bool:
        return self.last_turn is not None and self.last_turn <= turn

    def deadline_text(self, turn: int) -> str:
        if self.last_turn is None:
            return "it waits for your answer"
        if self.last_turn <= turn:
            return "it lapses when you press Continue"
        return f"answer by {format_turn(self.last_turn)}"


def _term_sheets(state: GameState, cid: int) -> list[Offer]:
    out: list[Offer] = []
    for rnd in state.rounds:
        if rnd.company_id != cid or rnd.status != "open":
            continue
        sheets = [s for s in state.sheets_of(rnd.id) if s.status == "offered"]
        if not sheets:
            continue
        n = len(sheets)
        out.append(
            Offer(
                "term_sheets",
                f"{n} term sheet{'s' if n != 1 else ''} for your {SERIES_LABELS[rnd.series]}",
                min(s.offered_turn for s in sheets),
                rnd.expires_turn,
                "fundraising",
                rnd.id,
            )
        )
    return out


def _bridges(state: GameState, cid: int) -> list[Offer]:
    return [
        Offer(
            "bridge",
            "A bridge offer from your investors",
            s.raised_turn,
            s.expires_turn if s.expires_turn is not None else s.raised_turn,
            "fundraising",
            s.id,
        )
        for s in state.company_safes(cid)
        if s.kind == "bridge"
        and s.status == "offered"
        # past its last month it can no longer be accepted; it is marked lapsed next month
        and (s.expires_turn is None or s.expires_turn >= state.turn)
    ]


def _approaches(state: GameState, cid: int) -> list[Offer]:
    from tst.sim.people.approaches import known

    out: list[Offer] = []
    for a in sorted(state.approaches, key=lambda x: x.id):
        if a.status != "pending" or not known(state, a.id):
            continue
        employment = state.employment_of(a.person_id)
        if employment is None or employment.company_id != cid or employment.status != "active":
            continue
        person = state.person(a.person_id)
        rival = state.company(a.rival_id)
        out.append(
            Offer(
                "approach",
                f"{rival.name} is trying to hire {person.first_name} {person.last_name}",
                a.made_turn,
                a.made_turn + 1,  # answered at the first Continue after it was made (15.6)
                "person",
                a.person_id,
            )
        )
    return out


def _raise_requests(state: GameState, cid: int, balance: Balance) -> list[Offer]:
    wait = balance.careers.raise_request.wait_months
    out: list[Offer] = []
    for r in state.careers.records:
        if r.raise_asked_turn is None:
            continue
        employment = state.employment_of(r.person_id)
        if employment is None or employment.company_id != cid or employment.status != "active":
            continue
        person = state.person(r.person_id)
        out.append(
            Offer(
                "raise_request",
                f"{person.first_name} {person.last_name} asked to talk about their pay",
                r.raise_asked_turn,
                r.raise_asked_turn + wait - 1,
                "person",
                r.person_id,
            )
        )
    return out


def _deals(state: GameState, cid: int) -> list[Offer]:
    return [
        Offer(
            "deal",
            f"The deal for {state.company(d.target_id).name} is blocked: accept the remedy "
            "or walk away",
            d.made_turn,
            None,
            "deals",
            None,
        )
        for d in sorted(state.deals, key=lambda x: x.id)
        if d.acquirer_id == cid and d.status == "blocked"
    ]


def open_offers(state: GameState, balance: Balance) -> tuple[Offer, ...]:
    """Every open offer of the player's, soonest deadline first (waiting ones last)."""
    cid = state.player.id
    found = [
        *_term_sheets(state, cid),
        *_bridges(state, cid),
        *_approaches(state, cid),
        *_raise_requests(state, cid, balance),
        *_deals(state, cid),
    ]
    # waiting offers (no deadline) sort after every dated one
    return tuple(
        sorted(
            found,
            key=lambda o: (o.last_turn is None, o.last_turn or 0, o.kind, o.link_id or 0),
        )
    )


def lapsing(state: GameState, balance: Balance) -> tuple[Offer, ...]:
    """The offers that lapse at the next Continue unless answered now."""
    return tuple(o for o in open_offers(state, balance) if o.lapses_now(state.turn))
