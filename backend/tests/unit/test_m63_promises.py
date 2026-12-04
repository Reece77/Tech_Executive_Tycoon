"""M63 sub-task 3 (docs/formulas.md 68.2, 68.5): a one-to-one's `listen` states a wish (truly
from a good relationship, seeded otherwise); the promise on offer answers it; a promise is kept
on engine facts or broken at its deadline, costing morale, loyalty and trust x broken_mult,
remembered for two years (a morale term and a higher chance of leaving), and a key person's
broken promise brings their reaction to the inbox."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from tests.helpers import fresh_game, make_person, with_employee
from tst.loader import load_all
from tst.sim.actions import apply_action
from tst.sim.actions.org import GiveRaise
from tst.sim.people import promises as pp
from tst.sim.people.ambitions import put_record
from tst.sim.people.career_phase import careers_month
from tst.sim.press import promises
from tst.sim.rng import RngFactory
from tst.sim.state import GameState
from tst.sim.talks import engine, opening
from tst.sim.talks.actions import outcome_action
from tst.sim.talks.models import Move, Talk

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


def _staffed(wish: tuple[str, ...] = ()) -> tuple[GameState, int]:
    state = replace(fresh_game(LOADED), turn=24)
    pid, ids = state.next_ids.take("person")
    state = replace(state, next_ids=ids)
    state = with_employee(LOADED, state, make_person(LOADED, pid, level="mid"), SALARY)
    state, _ = careers_month(state, RngFactory(5), B, D)
    if wish:
        record = state.careers.record(pid)
        assert record is not None
        state = put_record(state, replace(record, stated=wish, stated_turn=state.turn))
    return state, pid


def _founder(state: GameState) -> int:
    f = state.founder_of(state.player.id)
    assert f is not None
    return f.id


def _talk(state: GameState, pid: int) -> Talk:
    return opening.open_one_to_one(
        state, pid, RngFactory(state.save_meta.master_seed), B, D, morale_shown=60
    )


def _play(talk: Talk, *moves: str) -> Talk:
    while talk.status == "open":
        talk = engine.play(talk, tuple(Move(m) for m in moves), B.talks)
    return talk


def test_nothing_stated_offers_a_promotion_as_before() -> None:
    state, pid = _staffed()
    talk = _talk(state, pid)
    assert talk.offer is not None and talk.offer.kind == "promotion"


@pytest.mark.parametrize(
    ("wish", "kind"),
    [
        ("money", "raise"),
        ("impact", "project"),
        ("autonomy", "team"),
        ("family_time", "time_off"),
        ("learning", "mentor"),
        ("title", "promotion"),
        ("stability", "promotion"),
    ],
)
def test_the_offer_answers_the_stated_wish(wish: str, kind: str) -> None:
    state, pid = _staffed((wish,))
    talk = _talk(state, pid)
    assert talk.offer is not None and talk.offer.kind == kind
    ambition_q = next(q for q in talk.questions if q.topic == "ambition")
    assert any("They have said they want" in f for f in ambition_q.facts)


def test_the_promotion_move_makes_only_a_promotion() -> None:
    state, pid = _staffed(("money",))
    talk = _talk(state, pid)
    q = next(q for q in talk.questions if q.topic == "ambition")
    moves = engine.check_moves(talk, q, (Move("promise_promotion"), Move("promise")), 3)
    assert [m.kind for m in moves] == ["neutral", "promise"]


def test_listen_states_a_wish_seeded_and_truly_from_good_trust() -> None:
    state, pid = _staffed()
    record = state.careers.record(pid)
    assert record is not None
    rng = RngFactory(9)
    once = pp.state_wish(state, pid, rng, B).careers.record(pid)
    again = pp.state_wish(state, pid, rng, B).careers.record(pid)
    assert once is not None and once.stated == again.stated  # type: ignore[union-attr]
    assert len(once.stated) == 1 and once.stated_turn == state.turn
    # from clear_trust both ambitions, truly
    from tst.sim.people.relationships import Relationship, pair_key

    a, b = pair_key(pid, _founder(state))
    trusted = replace(state, relationships=(Relationship(a, b, 60.0, 10.0, 0),))
    told = pp.state_wish(trusted, pid, rng, B).careers.record(pid)
    assert told is not None and told.stated == record.ambitions


def _promised(wish: str) -> tuple[GameState, int, object]:
    state, pid = _staffed((wish,))
    talk = _play(_talk(state, pid), "promise")
    assert talk.effects is not None and talk.effects.promise is not None
    after = _apply(state, outcome_action(talk, _founder(state), SALARY, 0.05))
    p = next(x for x in after.promises if x.kind == talk.effects.promise.kind)
    return after, pid, p


def test_a_raise_promise_is_kept_by_the_raise() -> None:
    after, pid, p = _promised("money")
    assert p.baseline == 11_000_000 and p.deadline_turn == after.turn + 6  # type: ignore[attr-defined]
    raised = _apply(after, GiveRaise(_founder(after), pid, 11_000_000))
    rng = RngFactory(1)
    kept, logs = promises.check(raised, rng, B, D)
    assert next(x for x in kept.promises if x.id == p.id).status == "kept"  # type: ignore[attr-defined]
    assert any(log.template == "person_promise_kept" for log in logs)
    assert not pp.remembers_broken(kept, pid, B)


def test_a_broken_promise_costs_three_times_and_is_remembered() -> None:
    after, pid, p = _promised("money")
    due = replace(after, turn=p.deadline_turn)  # type: ignore[attr-defined]
    morale = due.person_state(pid).morale or 0
    loyalty = due.person(pid).personality["loyalty"]
    broken, logs = promises.check(due, RngFactory(1), B, D)
    assert (broken.person_state(pid).morale or 0) == pytest.approx(morale - 12)
    assert broken.person(pid).personality["loyalty"] == pytest.approx(max(1.0, loyalty - 3))
    assert any(log.template == "person_promise_broken" for log in logs)
    assert pp.remembers_broken(broken, pid, B)
    later = replace(broken, turn=broken.turn + 24)
    assert not pp.remembers_broken(later, pid, B)
    # one open promise a person: nothing is on offer while one is open
    assert _talk(after, pid).offer is None


def test_a_key_persons_broken_promise_brings_their_reaction() -> None:
    after, _pid, p = _promised("autonomy")
    due = replace(after, turn=p.deadline_turn)  # type: ignore[attr-defined]
    b = B.model_copy(update={"promises": B.promises.model_copy(update={"key_ca": 0.0})})
    _, logs = promises.check(due, RngFactory(1), b, D)
    reaction = next(log for log in logs if log.template == "promise_broken_reaction")
    assert any(r in reaction.message for r in B.careers.reactions.values())


def test_remote_working_keeps_a_time_off_promise() -> None:
    from tst.sim.actions.org import SetPolicy

    after, _pid, p = _promised("family_time")
    assert pp.verdict(after, p) is None  # type: ignore[arg-type]
    remote = _apply(after, SetPolicy(_founder(after), None, "remote"))
    assert pp.verdict(remote, p) == "kept"  # type: ignore[arg-type]
