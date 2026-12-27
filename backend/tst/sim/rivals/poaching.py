"""Poaching both ways (docs/formulas.md 15.6).

Rivals approach the player's people: an approach made in phase 2 is answered in phase 1 of
the next turn (stream `poach`, key `(approach_id,)`); an accepted offer is a resignation with
one month's notice, after which the person joins the rival as a key person.

The player poaches from rivals: a "Poach from a rival" search shows 2 to 4 of one rival's key
people as candidates who ask 1.3x their salary; the offer score loses 0.5 for leaving an
employer; a hire removes them from the rival, and a builder's leaving costs each of the
rival's products in their category 2 quality over the next 6 months (15.2).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

import numpy as np
from simcore.kernel.money import times

from tst.sim.data_models import Balance, GameData
from tst.sim.finance.captable import share_price
from tst.sim.hiring.models import Candidate, Search
from tst.sim.log import LogItem, inbox_item
from tst.sim.people.models import Employment
from tst.sim.rivals import formulas as f
from tst.sim.rivals.models import PoachApproach, RivalEffect, stream_key
from tst.sim.rng import RngFactory
from tst.sim.state import (
    GameState,
    with_approach,
    with_candidate,
    with_employment,
    with_person,
    with_rival_effect,
)

POACH_CHANNEL = "poach"


TARGET_KEY = 1  # tunable-exempt: tag of the target draw (M10d), apart from the answer's
ANSWER_KEY = 0  # tunable-exempt: tag of the employee's answer
RELEASE_KEY = 2  # tunable-exempt: tag of whether the rival meets a release fee (M77, 71.4)


def poach_draw(rng: RngFactory, turn: int, *key: int) -> float:
    """The `poach` stream's one call site (ADR-0013, amended in M12a): keyed by the rival's
    stable identity, never an approach id that more rivals would shift. Whom a new approach
    targets: (*rival key, TARGET_KEY), at most one approach a rival a month; an employee's
    answer: (*rival key, ANSWER_KEY, month the approach was made); whether the rival meets a
    release fee (M77, 71.4): (*rival key, RELEASE_KEY, month the approach was made)."""
    return float(rng.stream(turn, "poach", *key).random())


def answer_key(state: GameState, approach: PoachApproach) -> tuple[int, ...]:
    rival = state.company(approach.rival_id)
    return (*stream_key(rival.id, rival.rival_key), ANSWER_KEY, approach.made_turn)


def unvested_ratio(state: GameState, person_id: int) -> float:
    """u = unvested option value / annual salary at today's share price (14.2)."""
    employment = state.employment_of(person_id)
    if employment is None or not employment.salary_cents:
        return 0.0
    grant = state.grant_for(employment.id)
    price = share_price(state, employment.company_id)
    if grant is None or price is None:
        return 0.0
    # money-exact: ratio
    return float(grant.unvested * price) / employment.salary_cents


def approach_probability(
    state: GameState,
    approach: PoachApproach,
    balance: Balance,
    *,
    known_loyalty: float | None = None,
    data: GameData | None = None,
) -> float:
    """p for an approach at today's salary, morale, loyalty and options (15.6). The screens
    pass the displayed loyalty midpoint as `known_loyalty` and show only the band. M63 (68.7):
    with `data`, the true answer adds the person's ambitions and a broken promise they
    remember (HIDDEN; never in a screen's estimate)."""
    pb = balance.rivals.poach
    employment = state.employment_of(approach.person_id)
    person = state.person(approach.person_id)
    if employment is None or not employment.salary_cents:
        return 0.0
    morale = state.person_state(person.id).morale
    loyalty = person.personality["loyalty"] if known_loyalty is None else known_loyalty
    score = f.poach_score(
        # money-exact: ratio
        approach.offer_cents / employment.salary_cents,
        balance.morale.new_hire if morale is None else morale,
        loyalty,
        unvested_ratio(state, person.id),
        pb,
    )
    if data is not None and known_loyalty is None:
        from tst.sim.people.approaches import ambition_pull

        score += ambition_pull(state, approach, balance, data)
    from tst.sim.people.clauses import poach_hold

    score -= poach_hold(state, person.id, balance, data)  # M77 (71.4): agreed and known
    return f.poach_probability(score, pb)


def meets_release(
    state: GameState,
    approach: PoachApproach,
    rng: RngFactory,
    balance: Balance,
    cash_cents: Callable[[int], int] | None,
) -> bool:
    """M77 (71.4): the rival has the cash for a release fee in force and decides to pay it.
    Without a fee, true and nothing is drawn."""
    from tst.sim.people.clauses import meet_chance

    clause = state.careers.clause_of(approach.person_id)
    if clause is None or not clause.release_cents:
        return True
    rival = state.company(approach.rival_id)
    key = (*stream_key(rival.id, rival.rival_key), RELEASE_KEY, approach.made_turn)
    met = poach_draw(rng, state.turn, *key) < meet_chance(state, approach, balance)
    need = times(clause.release_cents, balance.careers.clauses.meet_cash)
    return met and (cash_cents is None or cash_cents(rival.id) >= need)


def answer_approaches(
    state: GameState,
    rng: RngFactory,
    balance: Balance,
    data: GameData | None = None,
    cash_cents: Callable[[int], int] | None = None,
) -> tuple[GameState, tuple[LogItem, ...]]:
    """Phase 1: each approach made before this turn is answered, by approach id. M63 (68.7):
    an approach the person did not tell of is declined without an inbox item. M77 (71.4): a
    release fee is met first, or the approach lapses; `cash_cents` gives a rival's cash."""
    from tst.sim.people.approaches import known
    from tst.sim.people.clauses import notice_end

    logs: list[LogItem] = []
    for approach in sorted(state.approaches, key=lambda a: a.id):
        if approach.status != "pending" or approach.made_turn >= state.turn:
            continue
        employment = state.employment_of(approach.person_id)
        person = state.person(approach.person_id)
        rival = state.company(approach.rival_id)
        name = f"{person.first_name} {person.last_name}"
        if (
            employment is None
            or employment.company_id != state.player.id
            or employment.status != "active"
            or rival.failed_turn is not None
        ):
            state = with_approach(
                state, replace(approach, status="lapsed", resolved_turn=state.turn)
            )
            continue
        if not meets_release(state, approach, rng, balance, cash_cents):
            state = with_approach(
                state, replace(approach, status="lapsed", resolved_turn=state.turn)
            )
            if known(state, approach.id):
                clause = state.careers.clause_of(person.id)
                logs.append(
                    inbox_item(
                        state.turn,
                        state.player.id,
                        "release_fee_refused",
                        link_kind="person",
                        link_id=person.id,
                        name=name,
                        rival=rival.name,
                        fee_cents=clause.release_cents if clause is not None else 0,
                    )
                )
            continue
        p = approach_probability(state, approach, balance, data=data)
        draw = poach_draw(rng, state.turn, *answer_key(state, approach))
        accepted = draw < p
        state = with_approach(
            state,
            replace(
                approach, status="accepted" if accepted else "declined", resolved_turn=state.turn
            ),
        )
        if not accepted and not known(state, approach.id):
            continue
        if not known(state, approach.id):  # M67r-B (review 11 item 1): disclosed on leaving
            from tst.sim.rivals.strategy.ledger import relate

            state = relate(state, approach.rival_id, state.player.id, "poaching", balance)
        if accepted:
            state = with_employment(
                state,
                replace(
                    employment,
                    status="notice",
                    end_turn=notice_end(state, person.id),
                    end_reason="poached",
                ),
            )
        logs.append(
            inbox_item(
                state.turn,
                state.player.id,
                "poach_accepted" if accepted else "poach_declined",
                link_kind="person",
                link_id=person.id,
                name=name,
                rival=rival.name,
            )
        )
    return state, tuple(logs)


def join_rivals(
    state: GameState, balance: Balance | None = None, data: GameData | None = None
) -> GameState:
    """Phase 1, after notices end: people who accepted an approach join the rival as key
    people at the offered salary (15.6), once a non-compete has run (M77, 71.4)."""
    for approach in state.approaches:
        if approach.status != "accepted":
            continue
        old = state.employment_of(approach.person_id)
        if old is not None:
            continue  # still serving notice (or rehired)
        ended = [
            e
            for e in state.employments
            if e.person_id == approach.person_id and e.end_reason == "poached"
        ]
        if not ended:
            continue
        last = max(ended, key=lambda e: e.id)
        clause = state.careers.clause_of(approach.person_id)
        if clause is not None and clause.noncompete_months and balance is not None and data:
            from tst.sim.people.clauses import law_months, rule_of, work_place

            left = last.end_turn if last.end_turn is not None else state.turn
            law = law_months(rule_of(work_place(state, last, balance, data), data), left)
            if state.turn < left + min(clause.noncompete_months, law):
                continue
        emp_id, ids = state.next_ids.take("rival_employment")
        state = with_employment(
            state.evolve(next_ids=ids),
            Employment(
                id=emp_id,
                person_id=approach.person_id,
                company_id=approach.rival_id,
                role=last.role,
                level=last.level,
                salary_cents=approach.offer_cents,
                equity_bp=0,
                start_turn=state.turn,
                end_turn=None,
                status="active",
            ),
        )
        state = with_approach(state, replace(approach, status="joined"))
    return state


# --- The player's poach channel -----------------------------------------------------------------


def poach_batch(
    state: GameState,
    search: Search,
    gen: np.random.Generator,
    balance: Balance,
    data: GameData,
) -> tuple[GameState, int]:
    """2 to 4 of the rival's key people in the search's role, as candidates asking 1.3x their
    salary (15.6). M71r-A (playtest 7 bug 6): with none in the role, people of the role's
    product function; never the rival's CEO or an executive (a CEO came as an engineer)."""
    pb = balance.rivals.poach
    count = int(gen.integers(int(pb.candidates.lo), int(pb.candidates.hi), endpoint=True))
    rival = search.rival_id
    if rival is None or state.company(rival).failed_turn is not None:
        return state, 0
    staff = sorted(
        (e for e in state.staff(rival) if e.status == "active"), key=lambda e: e.person_id
    )
    from tst.sim.press.names import rival_ceo_id

    ceo = rival_ceo_id(state, rival)
    staff = [e for e in staff if e.person_id != ceo and e.level != "exec"]
    function = data.role(search.role).product_function
    pool = [e for e in staff if e.role == search.role] or [
        e for e in staff if data.role(e.role).product_function == function
    ]
    taken = {c.person_id for c in state.candidates if c.status == "open"}
    pool = [e for e in pool if e.person_id not in taken]
    picks = (
        [
            pool[int(i)]
            for i in sorted(gen.choice(len(pool), size=min(count, len(pool)), replace=False))
        ]
        if pool
        else []
    )
    for e in picks:
        person = state.person(e.person_id)
        ask = times(e.salary_cents, pb.ask_mult)
        state = with_person(state, replace(person, salary_expectation_cents=ask))
        state = with_candidate(
            state,
            Candidate(
                person_id=person.id,
                company_id=search.company_id,
                search_id=search.id,
                channel=POACH_CHANNEL,  # type: ignore[arg-type]
                created_turn=state.turn,
                expires_turn=state.turn + balance.hiring.candidate_shelf_turns,
            ),
        )
    return state, len(picks)


def leave_rival(state: GameState, person_id: int, balance: Balance, data: GameData) -> GameState:
    """A poached key person leaves their rival; a builder's leaving costs quality (15.6)."""
    employment = next(
        (
            e
            for e in state.employments
            if e.person_id == person_id
            and e.counts_as_staff
            and not state.company(e.company_id).is_player
        ),
        None,
    )
    if employment is None:
        return state
    # a key person moving from a kept brand to its parent's group is an acquisition's move,
    # never poaching (product manager, 2026-11-05)
    owner = state.company(employment.company_id).parent_id
    moved = owner is not None and state.company(owner).is_player
    state = with_employment(
        state,
        replace(
            employment,
            status="ended",
            end_turn=state.turn,
            end_reason="acquired" if moved else "poached",
        ),
    )
    role = data.role(employment.role)
    if role.product_function != "builder":
        return state
    for product in state.company_products(employment.company_id):
        if product.status == "retired":
            continue
        effect_id, ids = state.next_ids.take("rival_effect")
        state = with_rival_effect(
            state.evolve(next_ids=ids),
            RivalEffect(
                id=effect_id,
                company_id=employment.company_id,
                kind="builder_left",
                start_turn=state.turn,
                end_turn=state.turn + balance.rivals.push_turns - 1,
                product_id=product.id,
            ),
        )
    return state
