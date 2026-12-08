"""A rival's approach, the person's side (docs/formulas.md 68.7, M63).

- `ambition_pull`: what the person's ambitions (HIDDEN) and the memory of a broken promise add
  to section 15.6's poach score.
- `decide_told`: whether the person tells the player of an approach made this month (stream
  `careers`, key `(2, *rival's stream key, person id, month)`); an untold approach is noted and
  shows nowhere: no inbox item, no market-news line or rival stance, no counter-offer or
  retention talk. The player learns of it only if the person resigns.

Pure. Only the player's people have career records, so rivals' people are unaffected."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace

from tst.sim.data_models import Balance, GameData
from tst.sim.people.ambitions import (
    APPROACH_FAMILY,
    MID_TRAIT,
    TRAIT_SPAN,
    career_gen,
    satisfaction,
)
from tst.sim.people.careers import ApproachNote
from tst.sim.rivals.models import PoachApproach, RivalMove, stream_key
from tst.sim.rng import RngFactory
from tst.sim.state import GameState

POACH_MOVE = "poach"  # tunable-exempt: the rival move's action (15.3)


def known(state: GameState, approach_id: int) -> bool:
    """The player knows of the approach: the person told them, or it predates M63."""
    note = state.careers.note(approach_id)
    return note is None or note.told


def known_approaches(state: GameState) -> tuple[PoachApproach, ...]:
    return tuple(a for a in state.approaches if known(state, a.id))


def visible_moves(state: GameState, moves: Iterable[RivalMove]) -> list[RivalMove]:
    """Rival moves without the approaches the player was not told of (one a rival a month)."""
    hidden = {(n.rival_id, n.made_turn) for n in state.careers.notes if not n.told}
    return [m for m in moves if not (m.action == POACH_MOVE and (m.company_id, m.turn) in hidden)]


def ambition_pull(
    state: GameState, approach: PoachApproach, balance: Balance, data: GameData
) -> float:
    """HIDDEN. 68.7's additions to the poach score from the person's stored ambitions (none
    before their first record) and a broken promise they remember."""
    from tst.sim.org.morale import market_mid_for
    from tst.sim.org.rules import is_remote
    from tst.sim.people.ambitions import facts_for
    from tst.sim.people.promises import remembers_broken

    pid = approach.person_id
    pull = balance.promises.memory_pull if remembers_broken(state, pid, balance) else 0.0
    record = state.careers.record(pid)
    e = state.employment_of(pid)
    if record is None or e is None or not e.salary_cents:
        return pull
    cfg = balance.careers.poach
    p = balance.careers.progress
    mid = market_mid_for(state, e, balance, data)
    facts = facts_for(
        state,
        record,
        e,
        # money-exact: ratio
        pay_ratio=e.salary_cents / mid if mid else 1.0,
        runway_term=0.0,
        remote=is_remote(state, e),
        crowded=False,
        data=data,
    )
    for kind in record.ambitions:
        if kind == "money":
            # money-exact: ratio
            pull += cfg.money_weight * (approach.offer_cents / e.salary_cents - 1)
        elif kind == "title":
            if facts.months_at_level >= p.title_months:
                pull += cfg.title_pull
        elif kind == "stability":
            pull -= cfg.stability_hold
        else:
            pull += cfg.unmet_pull * max(0.0, -satisfaction(kind, facts, balance))
    return pull


def tell_chance(state: GameState, person_id: int, balance: Balance) -> float:
    """HIDDEN. clamp(tell_base + tell_loyalty x (loyalty - 10.5) / 9.5 + tell_trust x trust /
    100, 0, 1) (68.7)."""
    from tst.sim.people.promises import trust

    cfg = balance.careers.poach
    loyalty = state.person(person_id).personality["loyalty"]
    p = (
        cfg.tell_base
        + cfg.tell_loyalty * (loyalty - MID_TRAIT) / TRAIT_SPAN
        + cfg.tell_trust * trust(state, person_id) / 100
    )
    return max(0.0, min(1.0, p))


def decide_told(
    state: GameState, rng: RngFactory, balance: Balance
) -> tuple[GameState, frozenset[int]]:
    """Phase 2, after the rivals' month: each approach made this month to one of the player's
    people (with a career record) is told or not. Returns the untold approaches' person ids."""
    from tst.sim.rivals.strategy.ledger import relate

    notes = {n.approach_id: n for n in state.careers.notes}
    untold: set[int] = set()
    told_by: list[int] = []  # the rivals whose approach the player learns of now
    for a in sorted(state.approaches, key=lambda x: x.id):
        if a.made_turn != state.turn or a.id in notes:
            continue
        e = state.employment_of(a.person_id)
        if e is None or e.company_id != state.player.id:
            continue
        if state.careers.record(a.person_id) is None:
            told_by.append(a.rival_id)  # without a record (hired this month) they tell
            continue
        # M67r-B (review 11 item 9): keyed by the rival's stable identity, never its id
        rival = state.company(a.rival_id)
        key = stream_key(rival.id, rival.rival_key)
        gen = career_gen(rng, state.turn, APPROACH_FAMILY, *key, a.person_id, state.turn)
        told = float(gen.random()) < tell_chance(state, a.person_id, balance)
        notes[a.id] = ApproachNote(a.id, told, a.rival_id, a.made_turn)
        if told:
            told_by.append(a.rival_id)
        else:
            untold.add(a.person_id)
    # M67r-B (review 11 item 1): the stance event only once the player knows (68.7)
    for rival_id in told_by:
        state = relate(state, rival_id, state.player.id, "poaching", balance)
    if len(notes) == len(state.careers.notes):
        return state, frozenset()
    out = tuple(notes[k] for k in sorted(notes))
    return state.evolve(careers=replace(state.careers, notes=out)), frozenset(untold)
