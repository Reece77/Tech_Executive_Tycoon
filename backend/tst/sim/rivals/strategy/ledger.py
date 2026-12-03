"""The relations ledger and the price-war records (docs/formulas.md 67.4-67.5).

`relate` is the one way an act between two companies moves their relation: it records the
observed event (what the player can see) and moves the hidden score. Pure; nothing here draws.
"""

from __future__ import annotations

from dataclasses import replace

from simcore.kernel import dmath

from tst.sim.calendar import MONTHS_PER_YEAR
from tst.sim.data_models import Balance
from tst.sim.rivals.strategy.models import (
    PriceWar,
    Relation,
    RelationEvent,
    RelationKind,
    StrategyState,
)
from tst.sim.state import GameState, derived

SCALE = 100.0  # tunable-exempt: the relation's -100 to +100 scale
STANCES = ("hostile", "cool", "neutral", "warm", "allied")  # 67.5, from relations.bands


def pair(a: int, b: int) -> tuple[int, int]:
    return (a, b) if a < b else (b, a)


def _by_pair(state: GameState) -> dict[tuple[int, int], Relation]:
    def index() -> dict[tuple[int, int], Relation]:
        return {(r.a_id, r.b_id): r for r in state.rival_strategy.relations}

    return derived(state, "relations_by_pair", index)


def score(state: GameState, a: int, b: int) -> float:
    """The hidden relation between two companies (0 when nothing has happened)."""
    found = _by_pair(state).get(pair(a, b))
    return found.score if found is not None else 0.0


def _with(state: GameState, strategy: StrategyState) -> GameState:
    return state.evolve(rival_strategy=strategy)


def relate(
    state: GameState, actor_id: int, other_id: int, kind: RelationKind, balance: Balance
) -> GameState:
    """`actor_id` did `kind` to `other_id` (67.5): the event is recorded and their relation
    moves by relations.events[kind], within -100 to +100."""
    if actor_id == other_id:
        return state
    delta = float(getattr(balance.relations.events, kind))
    a, b = pair(actor_id, other_id)
    now = score(state, a, b)
    new = Relation(a, b, max(-SCALE, min(SCALE, now + delta)))
    st = state.rival_strategy
    relations = tuple(
        sorted(
            (*(r for r in st.relations if (r.a_id, r.b_id) != (a, b)), new),
            key=lambda r: (r.a_id, r.b_id),
        )
    )
    event = RelationEvent(state.turn, actor_id, other_id, kind)
    return _with(state, replace(st, relations=relations, events=(*st.events, event)))


def decay_year(state: GameState, balance: Balance) -> GameState:
    """Each January (67.5): every score loses relations.decay of itself; a score that rounds
    to 0 is dropped; observed events older than relations.memory_years are dropped."""
    rb = balance.relations
    st = state.rival_strategy
    if not st.relations and not st.events:
        return state
    kept = tuple(
        Relation(r.a_id, r.b_id, r.score * (1 - rb.decay))
        for r in st.relations
        if round(r.score * (1 - rb.decay)) != 0
    )
    since = state.turn - rb.memory_years * MONTHS_PER_YEAR
    events = tuple(e for e in st.events if e.turn >= since)
    return _with(state, replace(st, relations=kept, events=events))


def observed_score(
    events: tuple[RelationEvent, ...], a: int, b: int, turn: int, balance: Balance
) -> float:
    """67.5's stance score from observed events only: each event between `a` and `b`, its
    delta decayed by relations.decay for every January since it, summed (never the hidden
    score: a relation's starting point or a misread would not show here)."""
    rb = balance.relations
    total = 0.0
    for e in events:
        if {e.actor_id, e.other_id} != {a, b}:
            continue
        januaries = turn // MONTHS_PER_YEAR - e.turn // MONTHS_PER_YEAR
        total += float(getattr(rb.events, e.kind)) * dmath.pow(1 - rb.decay, max(0, januaries))
    return max(-SCALE, min(SCALE, total))


def stance(value: float, balance: Balance) -> str:
    """hostile, cool, neutral, warm or allied (67.5): `value` against relations.bands."""
    hostile, cool, warm, allied = balance.relations.bands
    if value < hostile:
        return STANCES[0]
    if value < cool:
        return STANCES[1]
    if value <= warm:
        return STANCES[2]
    if value <= allied:
        return STANCES[3]  # tunable-exempt: index of 'warm'
    return STANCES[4]  # tunable-exempt: index of 'allied'


# --- Price wars (67.4) -----------------------------------------------------------------------


def _wars(state: GameState) -> dict[tuple[int, str], PriceWar]:
    def index() -> dict[tuple[int, str], PriceWar]:
        return {
            (w.product_id, w.segment): w
            for w in state.rival_strategy.wars
            if w.end_turn >= state.turn
        }

    return derived(state, "price_wars_running", index)


def in_war(state: GameState, product_id: int, segment: str) -> bool:
    """A price war runs on this product's segment this month."""
    return (product_id, segment) in _wars(state)


def start_war(state: GameState, war: PriceWar, balance: Balance) -> GameState:
    """Record a price war and its relation event (67.4-67.5)."""
    st = state.rival_strategy
    state = _with(state, replace(st, wars=(*st.wars, war)))
    return relate(state, war.company_id, war.target_id, "price_war", balance)


def prune(state: GameState, balance: Balance) -> GameState:
    """Price wars and launched copies older than strategy.moves_kept months are dropped."""
    st = state.rival_strategy
    since = state.turn - balance.strategy.moves_kept
    wars = tuple(w for w in st.wars if w.end_turn >= since)
    copies = tuple(c for c in st.copies if c.launch_turn >= since or c.product_id is None)
    if wars == st.wars and copies == st.copies:
        return state
    return _with(state, replace(st, wars=wars, copies=copies))


# --- Deals the ledger observes (67.5) ---------------------------------------------------------


def observe_deals(state: GameState, balance: Balance) -> GameState:
    """Phase 2: deals signed this month between two companies move their relation: a research
    licence (21.5) or a drug licence or platform deal (55.2) `licence`, a co-development
    partnership (55.2) `joint_venture`, a foundry contract with a named chip designer in the
    game (38.2) `supply_deal`, each from the side that signed it; and a rival's key person
    poached this month (15.6, phase 1) `poaching`, from the company they joined."""
    turn = state.turn
    found: list[tuple[int, int, RelationKind]] = []
    for e in state.employments:
        if e.end_turn == turn and e.end_reason == "poached":
            joined = state.employment_of(e.person_id)
            if joined is not None and joined.company_id != e.company_id:
                found.append((joined.company_id, e.company_id, "poaching"))
    for lic in state.licenses:
        if lic.turn == turn:
            found.append((lic.licensee_id, lic.licensor_id, "licence"))
    for deal in state.pharma_deals:
        if deal.turn != turn or deal.counterparty_id is None:
            continue
        if deal.kind == "co_develop":
            found.append((deal.company_id, deal.counterparty_id, "joint_venture"))
        elif deal.kind in ("in_license", "out_license", "platform"):
            found.append((deal.company_id, deal.counterparty_id, "licence"))
    if state.foundry_contracts:
        names = {c.name: c.id for c in state.companies}
        for contract in state.foundry_contracts:
            customer = names.get(contract.customer)
            if contract.signed_turn == turn and customer is not None:
                found.append((contract.company_id, customer, "supply_deal"))
    for actor, other, kind in found:
        state = relate(state, actor, other, kind, balance)
    return state
