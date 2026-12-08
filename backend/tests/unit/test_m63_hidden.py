"""M63 sub-task 7 (docs/formulas.md 68.10): paired-state hidden-value tests. Each varies one
hidden value (ambitions, a reservation's inputs, loyalty, true relationship values behind a
unit's chemistry) between two states that the engine otherwise treats alike, and every view
the API builds from people depth, the morale breakdown and the opening of a one-to-one or a
contract talk must be byte-identical."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from tests.helpers import fresh_game, make_person, with_employee
from tst.api import careers_views, org_views
from tst.loader import load_all
from tst.sim.negotiation import deals, engine
from tst.sim.people.ambitions import put_record
from tst.sim.people.career_phase import careers_month
from tst.sim.people.mentoring import chemistry_factors
from tst.sim.people.relationships import Relationship, relationship_label
from tst.sim.rng import RngFactory
from tst.sim.state import GameState, with_relationship
from tst.sim.talks import opening

LOADED = load_all(Path(__file__).resolve().parents[2] / "data")
B, D = LOADED.balance, LOADED.game_data
SALARY = 10_000_000


def _team(n: int = 3) -> tuple[GameState, list[int]]:
    state = fresh_game(LOADED)
    ids = []
    for _ in range(n):
        pid, nxt = state.next_ids.take("person")
        state = replace(state, next_ids=nxt)
        state = with_employee(LOADED, state, make_person(LOADED, pid, level="mid"), SALARY)
        ids.append(pid)
    state = replace(state, turn=B.careers.contract.default_term)  # their renewal is due
    state, _ = careers_month(state, RngFactory(5), B, D)
    return state, ids


def _plant_ambitions(state: GameState, pid: int, ambitions: tuple[str, ...]) -> GameState:
    record = state.careers.record(pid)
    assert record is not None
    return put_record(state, replace(record, ambitions=ambitions))


def _shown(state: GameState, pid: int) -> list[str]:
    """Every view people depth feeds, as JSON or repr."""
    talk = opening.open_one_to_one(
        state, pid, RngFactory(state.save_meta.master_seed), B, D, morale_shown=60
    )
    return [
        careers_views.career_out(state, pid, LOADED).model_dump_json(),
        "".join(u.model_dump_json() for u in careers_views.chemistry_out(state, LOADED)),
        org_views.morale_breakdown(
            state, state.player.id, pid, LOADED, 10**9, 10**7
        ).model_dump_json(),
        repr((talk.questions, talk.offer)),
    ]


def _contract_public(state: GameState, pid: int) -> str:
    """The talk's public reference and, M67r-B (review 11 item 22), what the player sees once
    it opens: the opening, the revealed range and Skip's terms."""
    rng = RngFactory(state.save_meta.master_seed)
    deal = deals.deal_for(
        state, "contract", {"occasion": "renewal", "person_id": pid},
        rng, {}, B, D,  # type: ignore[arg-type]
    )  # fmt: skip
    r = deal.ref
    neg = engine.open_negotiation(r, rng, state.turn, 1.0, (), 0, B)
    shown = (
        neg.opening,
        engine.revealed(neg, B.negotiation),
        engine.skip(neg, B.negotiation).final,
    )
    return repr((r.subject, r.terms, r.counterpart, r.facts, shown))


def _unrevealed(state: GameState, pid: int) -> GameState:
    """No range of the person shown (the loyalty a talk reads is then the scale's middle)."""
    return state.evolve(reveals=tuple(r for r in state.reveals if r.person_id != pid))


def test_ambitions_change_nothing_shown() -> None:
    """M67r-B (review 11 item 22): ambitions whose W_amb and reservation differ ('money'
    against 'impact'; the old pair was chosen to give equal W_amb), so the test fails if
    either reaches what is shown."""
    state, (pid, *_rest) = _team()
    a = _plant_ambitions(state, pid, ("money",))
    b = _plant_ambitions(state, pid, ("impact",))
    rng = RngFactory(state.save_meta.master_seed)
    params = {"occasion": "renewal", "person_id": pid}
    da = deals.deal_for(a, "contract", params, rng, {}, B, D)  # type: ignore[arg-type]
    db = deals.deal_for(b, "contract", params, rng, {}, B, D)  # type: ignore[arg-type]
    assert da.ref.zones != db.ref.zones  # the pair differs where it is hidden
    assert _shown(a, pid) == _shown(b, pid)
    assert _contract_public(a, pid) == _contract_public(b, pid)


def test_a_reservation_is_only_the_zone() -> None:
    """Money among the ambitions moves the reservation; the talk's public parts do not move
    and never carry it."""
    state, (pid, *_rest) = _team()
    a = _plant_ambitions(state, pid, ("money",))
    b = _plant_ambitions(state, pid, ("impact",))
    rng = RngFactory(state.save_meta.master_seed)
    params = {"occasion": "renewal", "person_id": pid}
    da = deals.deal_for(a, "contract", params, rng, {}, B, D)  # type: ignore[arg-type]
    db = deals.deal_for(b, "contract", params, rng, {}, B, D)  # type: ignore[arg-type]
    assert da.ref.zones != db.ref.zones
    assert _contract_public(a, pid) == _contract_public(b, pid)
    assert da.ref.zones is not None
    for cents in da.ref.zones[0]:
        assert str(cents) not in _contract_public(a, pid)


def test_loyalty_changes_nothing_in_the_career_views() -> None:
    state, (pid, *_rest) = _team()
    person = state.person(pid)

    def with_loyalty(v: float) -> GameState:
        p = replace(person, personality=person.personality.updated({"loyalty": v}))
        people = tuple(x if x.id != pid else p for x in state.people)
        return state.evolve(people=people)

    a, b = with_loyalty(4.0), with_loyalty(17.0)
    assert careers_views.career_out(a, pid, LOADED) == careers_views.career_out(b, pid, LOADED)
    # M67r-B (review 11 item 22): loyalty reaches the reservation, never the talk's opening,
    # range or Skip (with no range shown, both read the scale's middle)
    a, b = _unrevealed(a, pid), _unrevealed(b, pid)
    assert _contract_public(a, pid) == _contract_public(b, pid)


def test_chemistry_shows_labels_not_values() -> None:
    state, ids = _team()
    x, y = sorted(ids[:2])

    def with_value(v: float) -> GameState:
        rel = Relationship(a=x, b=y, value=v, start=v, since_turn=0)
        return with_relationship(state, rel)

    a, b = with_value(25.0), with_value(55.0)
    rb = B.relationships
    assert relationship_label(25.0, rb) == relationship_label(55.0, rb)
    assert chemistry_factors(a, a.player.id, B) != chemistry_factors(b, b.player.id, B)
    assert careers_views.chemistry_out(a, LOADED) == careers_views.chemistry_out(b, LOADED)
    for pid in (x, y):
        assert careers_views.career_out(a, pid, LOADED) == careers_views.career_out(b, pid, LOADED)
        # M67r-B (review 11 item 5): the morale page's relationships term, from the labels
        assert _shown(a, pid) == _shown(b, pid)
