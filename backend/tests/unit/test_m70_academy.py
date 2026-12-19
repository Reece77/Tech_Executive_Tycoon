"""M70 sub-tasks 3 and 4 (docs/formulas.md 69.4-69.5): partnerships and goodwill, the April
class, internships, graduate places, the September intake and employer reputation."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.helpers import fresh_game, make_person, with_employee
from tst.loader import load_all
from tst.sim.actions import apply_action
from tst.sim.calendar import ym_to_turn
from tst.sim.errors import InvalidActionError
from tst.sim.ledger import CASH, RECRUITING, RESEARCH
from tst.sim.people.models import PA_KEY
from tst.sim.rng import RngFactory
from tst.sim.state import GameState, with_employment
from tst.sim.talent import academy as ac
from tst.sim.talent import reputation as rp
from tst.sim.talent.actions import EndPartnership, OfferPlace, SignPartnership, TakeIntern
from tst.sim.talent.models import Place, Reputation
from tst.sim.talent.phase import talent_month

LOADED = load_all(Path(__file__).resolve().parents[2] / "data")
B, D = LOADED.balance, LOADED.game_data
assert D.universities is not None
UNIS = D.universities
RICH = {(1, "1000_cash", "USD"): 10**14}
MARCH_2012 = ym_to_turn(2012, 3)


def _apply(state: GameState, action: object) -> tuple[GameState, tuple[object, ...]]:
    out = apply_action(
        state,
        action,  # type: ignore[arg-type]
        RngFactory(state.save_meta.master_seed),
        B,
        D,
        RICH,  # type: ignore[arg-type]
        seq=1,
    )
    return out.new_state, tuple(out.ledger_entries)


def _month(state: GameState, seed: int | None = None) -> GameState:
    rng = RngFactory(state.save_meta.master_seed if seed is None else seed)
    out, _, _ = talent_month(state, rng, B, D)
    return out.evolve(turn=out.turn + 1)


def _founder(state: GameState) -> int:
    f = state.founder_of(1)
    assert f is not None
    return f.id


def _partnered(university: str = "stanford", kind: str = "careers") -> GameState:
    state = fresh_game(LOADED).evolve(turn=MARCH_2012)
    state, _ = _apply(state, SignPartnership(_founder(state), university, kind))  # type: ignore[arg-type]
    return state


def _april(university: str = "stanford", seed: int | None = None) -> GameState:
    """The class is seen in April's phase 8: the player acts on it from May."""
    return _month(_month(_partnered(university), seed), seed)


def test_signing_pays_the_first_years_fee_at_the_prestige_multiplier() -> None:
    state = fresh_game(LOADED).evolve(turn=MARCH_2012)
    state, entries = _apply(state, SignPartnership(_founder(state), "stanford", "research"))
    (entry,) = entries
    fee = round(B.talent.partnership.research_cents * B.talent.partnership.prestige_fee[5])
    lines = {line.account: line.amount for line in entry.lines}
    assert lines == {RESEARCH: fee, CASH: -fee}
    (p,) = state.talent.partnerships
    assert (p.university, p.kind, p.due_turn) == ("stanford", "research", MARCH_2012 + 12)
    with pytest.raises(InvalidActionError):
        _apply(state, SignPartnership(_founder(state), "stanford", "research"))


def test_the_fee_falls_due_each_anniversary_on_recruiting_for_careers() -> None:
    state = _partnered("waterloo")
    state = state.evolve(turn=MARCH_2012 + 12)
    out, entries, _ = talent_month(state, RngFactory(1), B, D)
    fee = round(B.talent.partnership.careers_cents * B.talent.partnership.prestige_fee[4])
    lines = [{line.account: line.amount for line in e.lines} for e in entries]
    assert {RECRUITING: fee, CASH: -fee} in lines
    assert out.talent.partnerships[0].due_turn == MARCH_2012 + 24


def test_a_research_grant_builds_goodwill_that_decays() -> None:
    state = _partnered("mit", "research")
    for _ in range(12):
        state = _month(state)
    g = state.talent.goodwill_of(1, "mit")
    assert 20 < g < 25  # 25 a year less the decay
    state, _ = _apply(state, EndPartnership(_founder(state), "mit", "research"))
    state = _month(state)
    assert state.talent.goodwill_of(1, "mit") == pytest.approx(g * (1 - 0.15 / 12))


def test_aprils_class_enters_the_pool_half_graduating_half_students() -> None:
    state = _april()
    entries = [e for e in state.talent.pool if e.university == "stanford"]
    size = UNIS.require("stanford").class_size
    assert len(entries) == size
    assert sum(e.source == "graduate" for e in entries) == round(size * 0.5)
    assert {e.source for e in entries} == {"graduate", "student"}
    for e in entries:
        p = state.person(e.person_id)
        assert p.level == "junior" and p.region == "north_america"
        assert 10 <= p.potential_ability <= 200
        # knowledge narrowed as a network introduction: potential narrower than a stranger's
        assert state.reveal(1, p.id).record(PA_KEY).hw < B.reveal.initial_hw.pa  # type: ignore[union-attr]


def test_the_class_is_seeded_and_prestige_sets_potential() -> None:
    a, b = _april(seed=7), _april(seed=7)
    ids = [e.person_id for e in a.talent.pool]
    assert [a.person(i) for i in ids] == [b.person(i) for i in ids]

    def mean_pa(uni: str) -> float:
        pas = []
        for seed in range(1, 25):
            s = _april(uni, seed)
            pas += [s.person(e.person_id).potential_ability for e in s.talent.pool]
        return sum(pas) / len(pas)

    assert mean_pa("stanford") > mean_pa("cape_town") + 15


def _student(state: GameState, source: str = "student") -> int:
    return next(e.person_id for e in state.talent.pool if e.source == source)


def test_an_intern_joins_in_june_and_leaves_at_the_end_of_august() -> None:
    state = _april()
    pid = _student(state)
    state, _ = _apply(state, TakeIntern(_founder(state), pid))
    (intern,) = state.talent.interns
    assert (intern.start_turn, intern.end_turn) == (ym_to_turn(2012, 6), ym_to_turn(2012, 8))
    state = _month(state)  # May
    assert state.employment_of(pid) is None
    state = _month(state)  # June
    e = state.employment_of(pid)
    assert e is not None and e.status == "active" and e.salary_cents == 300_000 * 12
    assert state.talent.entry(1, pid) is None
    state = _month(_month(state))  # July, August
    assert state.employment_of(pid) is None
    (e,) = [x for x in state.employments if x.person_id == pid]
    assert e.status == "ended" and e.end_reason == "internship"
    state = _month(state)  # September: no place, so they leave the game
    assert not state.talent.interns
    assert pid in {p.id for p in state.people}  # their ended employment keeps them on record


def test_the_intern_cap_counts_partnerships_and_headcount() -> None:
    state = _april()
    assert ac.intern_cap(state, 1, B) == 1 + 2 * 1 + len(state.staff(1)) // 25
    students = [e.person_id for e in state.talent.pool if e.source == "student"]
    for pid in students[:3]:
        state, _ = _apply(state, TakeIntern(_founder(state), pid))
    with pytest.raises(InvalidActionError):
        _apply(state, TakeIntern(_founder(state), students[3]))


def test_interns_are_taken_only_in_april_and_may() -> None:
    state = _april()
    pid = _student(state)
    with pytest.raises(InvalidActionError):
        _apply(state.evolve(turn=ym_to_turn(2012, 6)), TakeIntern(_founder(state), pid))


def test_a_graduating_students_place_is_answered_and_joins_in_september() -> None:
    joined = declined = 0
    for seed in range(1, 13):
        state = _april(seed=seed)
        pid = _student(state, "graduate")
        state, _ = _apply(state, OfferPlace(_founder(state), pid))
        state = _month(state, seed)
        (place,) = state.talent.places
        assert place.status in ("accepted", "declined")
        if place.status == "declined":
            declined += 1
            continue
        for _ in range(3):  # June to August
            state = _month(state, seed)
        assert state.employment_of(pid) is None
        state = _month(state, seed)  # September
        e = state.employment_of(pid)
        assert e is not None and e.level == "junior" and e.company_id == 1
        (g,) = state.talent.graduates
        assert (g.person_id, g.university, g.joined_turn) == (pid, "stanford", ym_to_turn(2012, 9))
        assert not state.talent.places
        joined += 1
    assert joined and declined


def test_acceptance_follows_reputation_goodwill_and_prestige() -> None:
    state = _april()
    pid = _student(state, "graduate")
    place = Place(1, pid, "stanford", state.turn, ym_to_turn(2012, 9))
    a = B.talent.accept
    assert ac.accept_chance(state, place, B, D) == pytest.approx(a.base - a.prestige * 2)
    rep = replace(state.talent, reputation=(Reputation(1, "north_america", 75.0),))
    state = state.evolve(talent=rep)
    assert ac.accept_chance(state, place, B, D) == pytest.approx(
        a.base + a.reputation * 0.5 - a.prestige * 2
    )
    place = replace(place, university="cape_town")
    assert ac.accept_chance(state, place, B, D) == pytest.approx(a.base + a.reputation * 0.5)


def test_an_intern_can_be_offered_a_place_for_next_september() -> None:
    state = _april()
    pid = _student(state)
    state, _ = _apply(state, TakeIntern(_founder(state), pid))
    with pytest.raises(InvalidActionError):
        _apply(state, OfferPlace(_founder(state), pid))  # not before the summer's end
    for _ in range(2):  # May and June
        state = _month(state)
    state, _ = _apply(state, OfferPlace(_founder(state), pid))
    (place,) = state.talent.places
    assert place.intern and place.join_turn == ym_to_turn(2013, 9)


def test_reputation_reverts_and_falls_with_a_layoff() -> None:
    state = _april()
    rec = state.talent.reputation_of(1, "north_america")
    assert rec is not None and rec.value == pytest.approx(50.0)
    staff = [e for e in state.staff(1) if not state.person(e.person_id).is_founder]
    if not staff:
        pid, ids = state.next_ids.take("person")
        state = with_employee(
            LOADED, state.evolve(next_ids=ids), make_person(LOADED, pid), 5_000_000
        )
        staff = [state.employment_of(pid)]  # type: ignore[list-item]
    e = staff[0]
    state = with_employment(
        state, replace(e, status="ended", end_turn=state.turn, end_reason="fired")
    )
    state = _month(state)
    rec = state.talent.reputation_of(1, "north_america")
    assert rec is not None and rec.value == pytest.approx(50.0 - B.talent.reputation.layoff)
    state = _month(state)
    rec2 = state.talent.reputation_of(1, "north_america")
    assert rec2 is not None and rec2.value == pytest.approx(rec.value + 0.02 * (50 - rec.value))
    assert rp.word(rec2.value, B) == "decent"


@settings(max_examples=40, deadline=None)
@given(st.floats(0, 100), st.lists(st.sampled_from(["fired", "resigned"]), max_size=60))
def test_reputation_stays_within_0_and_100(start: float, leavers: list[str]) -> None:
    state = _partnered()
    state = state.evolve(
        talent=replace(state.talent, reputation=(Reputation(1, "north_america", start),))
    )
    for reason in leavers:
        pid, ids = state.next_ids.take("person")
        state = with_employee(
            LOADED, state.evolve(next_ids=ids), make_person(LOADED, pid), 5_000_000
        )
        e = state.employment_of(pid)
        assert e is not None
        state = with_employment(
            state,
            replace(e, status="ended", end_turn=state.turn, end_reason=reason),  # type: ignore[arg-type]
        )
    state = rp.reputation_month(state, B, D)
    for r in state.talent.reputation:
        assert 0.0 <= r.value <= 100.0
