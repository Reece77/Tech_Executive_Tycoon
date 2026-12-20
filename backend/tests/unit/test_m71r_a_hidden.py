"""M71r-A (review 12 item 1, ruling 4): a contract talk's shown numbers come from what the
player sees of the person's skills (the revealed ranges' middles), never from their true
skills. The reproduction is review 12's own pair (R12-01): every skill moved, each observer's
reveal offset moved so every shown range is the same."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from tests.helpers import fresh_game, make_person, with_employee
from tst.loader import load_all
from tst.sim.negotiation import deals, engine
from tst.sim.negotiation.models import DealRef
from tst.sim.people import contracts as pc
from tst.sim.people.career_phase import careers_month
from tst.sim.people.formulas import EXACT_HALF_WIDTH
from tst.sim.people.models import current_ability, growth_role, role_ability
from tst.sim.people.reveal import revealed_range
from tst.sim.rng import RngFactory
from tst.sim.state import GameState, with_person, with_reveal

LOADED = load_all(Path(__file__).resolve().parents[2] / "data")
B, D = LOADED.balance, LOADED.game_data
SALARY = 3_000_000  # below V, so Skip's floor at today's pay doesn't hide V


def _due() -> tuple[GameState, int]:
    """An employee whose contract is up for renewal, seen through revealed ranges."""
    state = fresh_game(LOADED)
    pid, ids = state.next_ids.take("person")
    state = replace(state, next_ids=ids)
    state = with_employee(LOADED, state, make_person(LOADED, pid, level="mid"), SALARY)
    state = replace(state, turn=B.careers.contract.default_term)
    state, _ = careers_month(state, RngFactory(5), B, D)
    return state, pid


def skills_moved(state: GameState, pid: int, delta: float) -> GameState:
    """Every skill an observer is not shown exactly moved by `delta` (inside 1-20), and every
    observer's reveal offset moved by delta / hw, so each shown range is unchanged."""
    person = state.person(pid)
    reveals = [r for r in state.reveals if r.person_id == pid]
    exact = {k for r in reveals for k, rec in r.attributes if rec.hw < EXACT_HALF_WIDTH + 1}
    moved: dict[str, float] = {}
    items = []
    for k, v in person.skills.items:
        d = delta if v + delta <= 20.0 else -delta
        if k in exact or not 1.0 <= v + d <= 20.0:
            d = 0.0
        moved[k] = d
        items.append((k, v + d))
    state = with_person(state, replace(person, skills=replace(person.skills, items=tuple(items))))
    for rv in reveals:
        attrs = tuple(
            (k, replace(rec, offset=rec.offset + moved[k] / rec.hw) if moved.get(k) else rec)
            for k, rec in rv.attributes
        )
        state = with_reveal(state, replace(rv, attributes=attrs))
    return state


def _ref(state: GameState, pid: int) -> DealRef:
    rng = RngFactory(state.save_meta.master_seed)
    params = {"occasion": "renewal", "person_id": pid}
    return deals.deal_for(state, "contract", params, rng, {}, B, D).ref


def _shown(ref: DealRef, state: GameState) -> tuple[object, ...]:
    neg = engine.open_negotiation(ref, RngFactory(1), state.turn, 1.0, (), 0, B)
    b = B.negotiation
    return neg.opening, engine.revealed(neg, b), engine.skip(neg, b).final


def test_a_contracts_shown_numbers_ignore_true_skills() -> None:
    """R12-01: b's renewal opened at $122,000 instead of $118,000 with every shown range the
    same. Now the shown numbers are identical; the true reservation (the zone) still moves."""
    state, pid = _due()
    varied = skills_moved(state, pid, 3.0)
    player = state.player.id
    for key, _ in state.person(pid).skills.items:
        assert revealed_range(state.person(pid), state.reveal(player, pid), key) == (  # type: ignore[arg-type]
            revealed_range(varied.person(pid), varied.reveal(player, pid), key)  # type: ignore[arg-type]
        )
    assert current_ability(varied.person(pid), D) > current_ability(state.person(pid), D) + 1
    refs = [_ref(s, pid) for s in (state, varied)]
    assert refs[0].zones != refs[1].zones  # the true side reads the true skills
    assert refs[0].public_zones == refs[1].public_zones
    assert _shown(refs[0], state) == _shown(refs[1], varied)


def test_the_shown_ability_is_the_ranges_middles() -> None:
    state, pid = _due()
    person = state.person(pid)
    reveal = state.reveal(state.player.id, pid)
    assert reveal is not None
    a = pc.shown_ability(state, pid, D)
    assert a > 0
    assert pc.shown_ability(skills_moved(state, pid, 3.0), pid, D) == a
    without = state.evolve(reveals=tuple(r for r in state.reveals if r.person_id != pid))
    mid = replace(person.skills, items=tuple((k, 10.5) for k, _ in person.skills.items))
    assert pc.shown_ability(without, pid, D) == role_ability(mid, growth_role(person, D))
    assert person.skills  # a real person



def test_the_founders_skills_are_shown_exactly() -> None:
    """A talk's stored negotiator factor (`Hidden.skill`, 58.3) reads the founder's skills,
    and the player is shown those exactly (hw 0 from the start, people/reveal.py), so the
    revealed range's width, which reads the factor, uses only what is shown. The harness lists
    `Hidden.skill` as derived from shown values on this premise; it holds on every save."""
    state, _ = _due()
    founder = state.founder_of(state.player.id)
    assert founder is not None
    reveal = state.reveal(state.player.id, founder.id)
    assert reveal is not None
    person = state.person(founder.id)
    for key, value in person.skills.items:
        assert revealed_range(person, reveal, key) == (round(value), round(value)), key
