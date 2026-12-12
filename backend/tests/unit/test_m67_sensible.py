"""M67 sub-task 2 (`tst.balance.sensible`): v7's sensible player in every balance script. A
junior gets a mentor of their family, an open raise request is answered by a contract talk, a
stated wish for money is promised only as a raise the script then pays, a promise that cannot
be kept is never made, and the month's moves are the same from the same state (seeded)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from tests.helpers import make_person, with_employee
from tst.balance import m30, sensible
from tst.balance.game import Game, start_game
from tst.loader import load_all
from tst.sim.people.ambitions import put_record
from tst.sim.people.career_phase import careers_month
from tst.sim.rng import RngFactory

LOADED = load_all(Path(__file__).resolve().parents[2] / "data")
B = LOADED.balance
SALARY = 10_000_000


def _game(levels: tuple[str, ...]) -> tuple[Game, list[int]]:
    game = start_game(LOADED, 3)
    state = replace(game.state, turn=24)
    pids = []
    for level in levels:
        pid, ids = state.next_ids.take("person")
        state = replace(state, next_ids=ids)
        state = with_employee(LOADED, state, make_person(LOADED, pid, level=level), SALARY)
        pids.append(pid)
    state, _ = careers_month(state, RngFactory(5), B, LOADED.game_data)
    game.state = state
    return game, pids


def _wish(game: Game, pid: int, wish: str) -> None:
    record = game.state.careers.record(pid)
    assert record is not None
    game.state = put_record(game.state, replace(record, stated=(wish,), stated_turn=24))


def _teacher(game: Game, pid: int, skill: float = 18.0) -> None:
    """The player sees `pid`'s mentoring skill exactly (a half-width of 0)."""
    from tst.sim.people.models import RevealRecord, RevealState
    from tst.sim.state import with_person, with_reveal

    person = game.state.person(pid)
    state = with_person(
        game.state, replace(person, skills=person.skills.updated({"mentoring": skill}))
    )
    old = state.reveal(1, pid)
    kept = tuple((k, r) for k, r in old.attributes if k != "mentoring") if old else ()
    rec = RevealRecord(0.0, 0.0, state.turn)
    attrs = (*kept, ("mentoring", rec))
    reveal = RevealState(1, pid, attrs, None, ()) if old is None else replace(old, attributes=attrs)
    game.state = with_reveal(state, reveal)


def _unhappy(game: Game, pid: int) -> None:
    from tst.sim.state import with_person_state

    ps = game.state.person_state(pid)
    game.state = with_person_state(game.state, replace(ps, morale=sensible.TALK_MORALE - 10))


def test_a_junior_gets_a_mentor_of_their_family() -> None:
    game, (junior, senior) = _game(("junior", "senior"))
    _teacher(game, senior)
    sensible.mentoring(game)
    pair = game.state.careers.mentor_of(junior)
    assert pair is not None and pair.mentor_id == senior
    assert game.state.careers.mentor_of(senior) is None


def test_no_mentor_no_pair() -> None:
    game, (junior,) = _game(("junior",))
    sensible.mentoring(game)
    assert game.state.careers.mentor_of(junior) is None


def test_a_mentor_who_cannot_be_seen_to_teach_is_not_paired() -> None:
    game, (junior, senior) = _game(("junior", "senior"))
    _teacher(game, senior, B.mentoring.q_mid)  # teaches nothing (68.4)
    sensible.mentoring(game)
    assert game.state.careers.mentor_of(junior) is None


def test_a_content_senior_gets_no_one_to_one() -> None:
    game, (pid,) = _game(("senior",))
    _wish(game, pid, "money")
    from tst.sim.state import with_person_state

    ps = game.state.person_state(pid)
    game.state = with_person_state(game.state, replace(ps, morale=sensible.TALK_MORALE + 10))
    sensible.one_to_ones(game)
    assert f"talk:{pid}" not in game.notes


def test_an_open_raise_request_is_answered_by_a_contract_talk() -> None:
    game, (pid,) = _game(("mid",))
    record = game.state.careers.record(pid)
    assert record is not None
    game.state = put_record(game.state, replace(record, raise_asked_turn=24))
    before = game.state.employment_of(pid)
    sensible.contract_talks(game)
    after = game.state.employment_of(pid)
    answered = game.state.careers.record(pid)
    assert answered is not None and answered.raise_asked_turn is None
    assert before is not None and after is not None and after.salary_cents >= before.salary_cents
    assert game.notes["raises_answered"] == 1


def test_a_money_wish_is_promised_as_a_raise_and_kept() -> None:
    game, (pid,) = _game(("senior",))
    _wish(game, pid, "money")
    _unhappy(game, pid)
    sensible.one_to_ones(game)
    promise = next(p for p in game.state.promises if p.level == pid)
    assert promise.kind == "raise" and promise.open
    sensible.keep_promises(game)
    e = game.state.employment_of(pid)
    assert e is not None and e.salary_cents >= promise.baseline
    assert game.notes["promises"] == 1


def test_a_wish_the_script_cannot_keep_is_only_heard() -> None:
    game, (pid,) = _game(("senior",))
    _wish(game, pid, "autonomy")  # a team of their own: never promised by a script
    _unhappy(game, pid)
    sensible.one_to_ones(game)
    assert not [p for p in game.state.promises if p.level == pid]
    assert game.notes[f"talk:{pid}"] == 24
    sensible.one_to_ones(game)  # once a year
    assert "promises" not in game.notes


def test_the_month_is_seeded() -> None:
    def month() -> str:
        game, (pid, _senior, _junior) = _game(("mid", "senior", "junior"))
        record = game.state.careers.record(pid)
        assert record is not None
        game.state = put_record(game.state, replace(record, raise_asked_turn=24))
        _teacher(game, _senior)
        _unhappy(game, _senior)
        sensible.step(game)
        return m30.month_digest(m30.Digester(), game)

    assert month() == month()


def _war(rival_price: int) -> tuple[Game, int]:
    from tests.helpers import with_product
    from tst.sim.rivals.strategy.ledger import start_war
    from tst.sim.rivals.strategy.models import PriceWar
    from tst.sim.state import with_product_segment

    game, _ = _game(())
    game.state = with_product(game.state, prices={"smb": 4000})
    mine = max(p.id for p in game.state.company_products(1))
    theirs = next(
        p
        for p in game.state.products
        if p.company_id != 1
        and p.category == "b2b_saas"
        and game.state.product_segment(p.id, "smb") is not None
    )
    seg = game.state.product_segment(theirs.id, "smb")
    assert seg is not None
    game.state = with_product_segment(game.state, replace(seg, price_cents=rival_price))
    war = PriceWar(theirs.company_id, 1, theirs.id, "smb", 24, 35)
    game.state = start_war(game.state, war, B)
    return game, mine


def test_a_price_war_is_met_at_most_war_cut_below_the_pre_war_price() -> None:
    game, mine = _war(3000)
    sensible.price_wars(game)
    seg = game.state.product_segment(mine, "smb")
    assert seg is not None and seg.price_cents == 3600  # 4000 x (1 - 0.10)
    game, mine = _war(3900)
    sensible.price_wars(game)
    seg = game.state.product_segment(mine, "smb")
    assert seg is not None and seg.price_cents == 3900  # met at the rival's price
