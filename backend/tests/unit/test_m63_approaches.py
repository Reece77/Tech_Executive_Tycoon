"""M63 sub-task 6 (docs/formulas.md 68.7): a rival's approach reads the person's ambitions and
a broken promise they remember; the person tells the player of it or not (seeded), and an
untold approach shows nowhere (no counter, no retention talk, no market-news line)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from tests.helpers import fresh_game, make_person, with_employee
from tst.loader import load_all
from tst.sim.errors import NegotiationRuleError
from tst.sim.people import approaches as ap
from tst.sim.people.ambitions import put_record
from tst.sim.people.career_phase import careers_month
from tst.sim.people.careers import ApproachNote
from tst.sim.rivals.models import PoachApproach, RivalMove
from tst.sim.rivals.poaching import approach_probability
from tst.sim.rng import RngFactory
from tst.sim.state import GameState, with_approach

LOADED = load_all(Path(__file__).resolve().parents[2] / "data")
B, D = LOADED.balance, LOADED.game_data
SALARY = 10_000_000


def _approached(ambitions: tuple[str, ...] = ("money",)) -> tuple[GameState, PoachApproach]:
    state = replace(fresh_game(LOADED), turn=30)
    pid, ids = state.next_ids.take("person")
    state = replace(state, next_ids=ids)
    state = with_employee(LOADED, state, make_person(LOADED, pid, level="mid"), SALARY)
    state, _ = careers_month(state, RngFactory(5), B, D)
    record = state.careers.record(pid)
    assert record is not None
    state = put_record(state, replace(record, ambitions=ambitions))
    rival = next(c for c in state.companies if not c.is_player)
    approach = PoachApproach(1, rival.id, pid, SALARY * 13 // 10, state.turn)
    return with_approach(state, approach), approach


def test_money_pulls_and_stability_holds() -> None:
    state, a = _approached(("money",))
    money = ap.ambition_pull(state, a, B, D)
    assert money == pytest.approx(B.careers.poach.money_weight * 0.3)
    state, a = _approached(("stability",))
    assert ap.ambition_pull(state, a, B, D) == pytest.approx(-B.careers.poach.stability_hold)


def test_the_true_answer_reads_ambitions_but_a_screen_does_not() -> None:
    state, a = _approached(("money",))
    plain = approach_probability(state, a, B)
    true = approach_probability(state, a, B, data=D)
    shown = approach_probability(state, a, B, known_loyalty=10.5, data=D)
    assert true > plain
    assert shown == approach_probability(state, a, B, known_loyalty=10.5)


def test_told_or_not_is_seeded_and_noted() -> None:
    state, a = _approached()
    once, untold_once = ap.decide_told(state, RngFactory(11), B)
    again, untold_again = ap.decide_told(state, RngFactory(11), B)
    assert once.careers.notes == again.careers.notes and untold_once == untold_again
    note = once.careers.note(a.id)
    assert note is not None and note.rival_id == a.rival_id and note.made_turn == a.made_turn
    assert (a.person_id in untold_once) == (not note.told)
    # decided once: a second call changes nothing
    assert ap.decide_told(once, RngFactory(99), B)[0] is once


def test_the_tell_chance_is_a_probability() -> None:
    state, a = _approached()
    assert 0.0 <= ap.tell_chance(state, a.person_id, B) <= 1.0


def test_some_seeds_tell_and_some_do_not() -> None:
    told = 0
    for seed in range(40):
        state, a = _approached()
        out, _ = ap.decide_told(state, RngFactory(seed), B)
        note = out.careers.note(a.id)
        assert note is not None
        told += note.told
    assert 0 < told < 40


def _untold(state: GameState, a: PoachApproach) -> GameState:
    note = ApproachNote(a.id, False, a.rival_id, a.made_turn)
    return state.evolve(careers=replace(state.careers, notes=(note,)))


def test_an_untold_approach_shows_nowhere() -> None:
    from tst.sim.actions import apply_action  # noqa: F401 (imports negotiation in order)
    from tst.sim.negotiation.actions import pending_approach

    state, a = _approached()
    assert pending_approach(state, a.id) == a
    hidden = _untold(state, a)
    assert not ap.known(hidden, a.id)
    assert ap.known_approaches(hidden) == ()
    with pytest.raises(NegotiationRuleError):
        pending_approach(hidden, a.id)
    move = RivalMove(
        id=1, company_id=a.rival_id, turn=a.made_turn, action="poach",
        product_id=None, segment=None, detail="Rival approached one of your people",
    )  # fmt: skip
    assert ap.visible_moves(state, [move]) == [move]
    assert ap.visible_moves(hidden, [move]) == []
