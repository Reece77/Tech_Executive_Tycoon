"""M70 sub-task 6 (docs/formulas.md 69.6): rivals shortlist from the player's pool, race the
player for contested prospects and approach the player's own graduates."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from tests.helpers import fresh_game, make_person, with_employee
from tst.loader import load_all
from tst.sim.data_models import Balance
from tst.sim.rng import RngFactory
from tst.sim.state import GameState, with_person
from tst.sim.talent.models import Graduate, PoolEntry, RivalShortlist
from tst.sim.talent.rivals import rivals_month

LOADED = load_all(Path(__file__).resolve().parents[2] / "data")
B, D = LOADED.balance, LOADED.game_data


def _tuned(**rivals: float) -> Balance:
    r = B.talent.rivals.model_copy(update=rivals)
    return B.model_copy(update={"talent": B.talent.model_copy(update={"rivals": r})})


def _pooled(n: int = 3, turn: int = 30) -> tuple[GameState, list[int]]:
    """A game with `n` generated people in the player's pool, potentials 100, 110, 120..."""
    state = fresh_game(LOADED).evolve(turn=turn)
    ids = []
    entries = []
    for i in range(n):
        pid, nxt = state.next_ids.take("person")
        state = state.evolve(next_ids=nxt)
        person = replace(make_person(LOADED, pid), potential_ability=100.0 + 10 * i)
        state = with_person(state, person)
        entries.append(PoolEntry(1, pid, turn, "freelancer"))
        ids.append(pid)
    return state.evolve(talent=replace(state.talent, pool=tuple(entries))), ids


def _run(state: GameState, balance: Balance, seed: int = 1) -> tuple[GameState, list[object]]:
    out, logs = rivals_month(state, RngFactory(seed), balance, D)
    return out, list(logs)


def test_without_a_pool_or_graduates_rivals_draw_nothing() -> None:
    class Refuse(RngFactory):
        def stream(self, *args: object, **kw: object):  # type: ignore[no-untyped-def, override]
            raise AssertionError("drew")

    state = fresh_game(LOADED).evolve(turn=30)
    out, logs = rivals_month(state, Refuse(1), B, D)
    assert out is state and logs == []


def test_a_rival_shortlists_the_best_true_potential_of_its_picks() -> None:
    state, ids = _pooled(1)
    out, logs = _run(state, _tuned(shortlist=1.0, sign=0.0))
    assert logs == []  # a shortlist is hidden: no inbox item
    assert out.talent.shortlists
    assert {s.person_id for s in out.talent.shortlists} == {ids[0]}
    state, ids = _pooled(3)
    out, _ = _run(state, _tuned(shortlist=1.0, sign=0.0, picks=40))
    assert {s.person_id for s in out.talent.shortlists} == {ids[2]}  # the highest potential


def test_shortlisting_is_seeded() -> None:
    state, _ = _pooled(3)
    balance = _tuned(shortlist=0.3, sign=0.0)
    a, _ = _run(state, balance, 5)
    b, _ = _run(state, balance, 5)
    assert a.talent.shortlists == b.talent.shortlists


def _shortlisted(approached: bool) -> tuple[GameState, int]:
    state, ids = _pooled(1)
    rival = next(c for c in state.rivals())
    pid = ids[0]
    entry = replace(state.talent.pool[0], approached_turn=29 if approached else None)
    talent = replace(state.talent, pool=(entry,), shortlists=(RivalShortlist(rival.id, pid, 29),))
    return state.evolve(talent=talent), pid


def test_the_race_is_faster_once_the_player_has_approached() -> None:
    balance = _tuned(shortlist=0.0, sign=0.0, sign_contested=1.0)
    state, pid = _shortlisted(approached=False)
    out, _ = _run(state, balance)
    assert out.talent.entry(1, pid) is not None
    state, pid = _shortlisted(approached=True)
    out, logs = _run(state, balance)
    assert out.talent.entry(1, pid) is None
    assert not out.talent.shortlists
    assert pid not in {p.id for p in out.people}  # a signed generated person leaves the game
    assert [x.template for x in logs] == ["prospect_signed_elsewhere"]  # type: ignore[attr-defined]


def test_rivals_approach_the_strongest_own_graduate_once_strategies_act() -> None:
    state = fresh_game(LOADED).evolve(turn=B.strategy.from_turn + 8)
    grads = []
    for i in range(2):
        pid, nxt = state.next_ids.take("person")
        state = state.evolve(next_ids=nxt)
        person = make_person(LOADED, pid)
        skills = person.skills.updated({k: 8.0 + 4 * i for k in D.skill_keys})
        state = with_employee(LOADED, state, replace(person, skills=skills), 5_000_000)
        grads.append(Graduate(1, pid, "stanford", state.turn - 12, 50.0, state.turn - 12))
    state = state.evolve(talent=replace(state.talent, graduates=tuple(grads)))
    out, logs = _run(state, _tuned(graduate_poach=10.0))
    made = [a for a in out.approaches if a.made_turn == state.turn]
    assert made
    first = min(made, key=lambda a: a.id)
    assert first.person_id == grads[1].person_id  # the first rival takes the strongest
    assert len({a.person_id for a in made}) == len(made)  # one approach a graduate at a time
    assert first.offer_cents == round(5_000_000 * B.talent.rivals.graduate_offer)
    assert logs
    early = state.evolve(turn=30)
    out, _ = _run(early, _tuned(graduate_poach=10.0))
    assert not [a for a in out.approaches if a.made_turn == 30]
