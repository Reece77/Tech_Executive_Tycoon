"""M70 sub-task 2 (docs/formulas.md 69.1-69.3): scouts, finds, the pool, watching and biased
reports. Ranges narrow as specified; a biased scout's centre is off by the bias; the stream is
seeded and keyed by stable ids; a game without the pipeline draws nothing."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.helpers import fresh_game, make_person, with_employee
from tst.loader import load_all
from tst.sim.actions import apply_action
from tst.sim.data_models import Balance
from tst.sim.errors import InvalidActionError
from tst.sim.people.generator import generate_person
from tst.sim.people.models import PA_KEY, Person
from tst.sim.rng import RngFactory
from tst.sim.state import GameState, with_person
from tst.sim.talent import scouts as sc
from tst.sim.talent.actions import ApproachProspect, AssignScout, Shortlist, Watch
from tst.sim.talent.phase import talent_month
from tst.sim.talent.pool import scouting_month

LOADED = load_all(Path(__file__).resolve().parents[2] / "data")
B, D = LOADED.balance, LOADED.game_data
SALARY = 8_000_000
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


def _with_judgement(person: Person, judgement: float, network: float = 10.0) -> Person:
    skills = person.skills.updated({sc.JUDGEMENT: judgement, sc.NETWORK: network})
    return replace(person, skills=skills)


def _scouted(judgement: float = 16.0, network: float = 14.0) -> tuple[GameState, int]:
    """A fresh game with one talent scout on staff, assigned to North America."""
    state = fresh_game(LOADED).evolve(turn=24)
    pid, ids = state.next_ids.take("person")
    state = state.evolve(next_ids=ids)
    scout = _with_judgement(make_person(LOADED, pid, role="talent_scout"), judgement, network)
    state = with_employee(LOADED, state, scout, SALARY)
    founder = state.founder_of(1)
    assert founder is not None
    state = _apply(state, AssignScout(founder.id, pid, "north_america"))
    return state, pid


def _month(state: GameState) -> GameState:
    out, _, _ = scouting_month(state, RngFactory(state.save_meta.master_seed), B, D)
    return out.evolve(turn=out.turn + 1)


def test_an_assignment_records_the_specialism_from_displayed_values() -> None:
    state, pid = _scouted()
    (a,) = state.talent.assignments
    assert (a.scout_id, a.company_id, a.region, a.family) == (pid, 1, "north_america", None)
    assert a.specialism == sc.specialism(state, 1, pid, D)
    assert a.specialism in ("technical", "business", "leadership")


def test_only_a_talent_scout_on_staff_can_be_assigned() -> None:
    state = fresh_game(LOADED)
    pid, ids = state.next_ids.take("person")
    state = with_employee(LOADED, state.evolve(next_ids=ids), make_person(LOADED, pid), SALARY)
    founder = state.founder_of(1)
    assert founder is not None
    with pytest.raises(InvalidActionError):
        _apply(state, AssignScout(founder.id, pid, "north_america"))


def test_scouts_find_people_into_the_pool_with_strangers_ranges() -> None:
    state, pid = _scouted()
    for _ in range(4):
        state = _month(state)
    pool = state.talent.pool
    assert pool, "a network-14 scout finds someone in four months"
    initial = B.reveal.initial_hw
    for entry in pool:
        assert entry.company_id == 1 and entry.scout_id == pid
        assert entry.source in ("rival", "freelancer")
        reveal = state.reveal(1, entry.person_id)
        assert reveal is not None
        assert reveal.record(PA_KEY).hw == initial.pa  # a stranger's potential (69.2)
    assert len(pool) <= B.talent.pool.cap


def test_finds_are_seeded_and_keyed_by_the_scout() -> None:
    one, _ = _scouted()
    two, _ = _scouted()
    for _ in range(3):
        one, two = _month(one), _month(two)
    assert one.talent == two.talent
    assert [p.id for p in one.people] == [p.id for p in two.people]


def test_a_game_without_the_pipeline_draws_nothing() -> None:
    state = fresh_game(LOADED)

    class Refuse(RngFactory):
        def stream(self, turn: int, name: str, *key: int):  # type: ignore[no-untyped-def]
            assert name != "talent", "stream talent drawn before the pipeline's first record"
            return super().stream(turn, name, *key)

    out, entries, logs = talent_month(state, Refuse(3), B, D)
    assert out is state and entries == () and logs == ()


def _watched(judgement: float, months: int) -> tuple[GameState, int, int]:
    state, scout_id = _scouted(judgement)
    for _ in range(3):
        state = _month(state)
    entry = state.talent.pool[0]
    founder = state.founder_of(1)
    assert founder is not None
    state = _apply(state, Shortlist(founder.id, entry.person_id))
    state = _apply(state, Watch(founder.id, scout_id, entry.person_id))
    for _ in range(months):
        state = _month(state)
    return state, scout_id, entry.person_id


def test_watching_narrows_each_range_by_the_formula() -> None:
    state, scout_id, pid = _watched(16.0, 1)
    report = state.talent.report(scout_id, pid)
    assert report is not None and report.months == 1
    a = state.talent.assignment(scout_id)
    assert a is not None
    w, initial = B.talent.watch, B.reveal.initial_hw
    j = 16.0
    pa_factor = min(1.0, max(0.1, j / B.reveal.pa_scout_divisor))
    assert report.record(PA_KEY).hw == pytest.approx(
        initial.pa * (1 - w.strength * w.potential * pa_factor)
    )
    groups = sc.skill_groups(D)
    for key in D.skill_keys:
        m = w.specialism if groups[key] == a.specialism else w.other
        assert report.record(key).hw == pytest.approx(
            initial.skill * (1 - w.strength * m * (0.5 + j / 40))
        )


def test_potential_narrows_slowest_and_the_specialism_fastest() -> None:
    state, scout_id, pid = _watched(16.0, 6)
    report = state.talent.report(scout_id, pid)
    a = state.talent.assignment(scout_id)
    assert report is not None and a is not None and report.months == 6
    initial = B.reveal.initial_hw
    groups = sc.skill_groups(D)
    kept = {k: report.record(k).hw / initial.skill for k in D.skill_keys}
    pa_kept = report.record(PA_KEY).hw / initial.pa
    spec = [v for k, v in kept.items() if groups[k] == a.specialism]
    other = [v for k, v in kept.items() if groups[k] != a.specialism]
    assert max(spec) < min(other) < pa_kept


def test_a_good_scouts_six_months_narrow_potential_by_more_than_half() -> None:
    state, scout_id, pid = _watched(16.0, 6)
    report = state.talent.report(scout_id, pid)
    assert report is not None
    assert report.record(PA_KEY).hw < B.reveal.initial_hw.pa / 2
    assert sc.confidence(report, B) > 50


def test_a_biased_reports_centre_is_off_by_the_bias() -> None:
    state, scout_id, pid = _watched(4.0, 24)  # a weak scout watching two years
    report = state.talent.report(scout_id, pid)
    person = state.person(pid)
    assert report is not None
    assert report.bias_pa != 0.0
    lo, hi = sc.report_range(person, report, PA_KEY, B)
    rec = report.record(PA_KEY)
    centre = person.potential_ability + report.bias_pa
    assert (lo + hi) / 2 == pytest.approx(centre - rec.hw * rec.offset, abs=1.0)
    # the same report from an unbiased scout is centred on the truth
    fair = replace(report, bias_pa=0.0)
    flo, fhi = sc.report_range(person, fair, PA_KEY, B)
    assert flo <= person.potential_ability <= fhi
    assert ((lo + hi) - (flo + fhi)) / 2 == pytest.approx(report.bias_pa, abs=1.0)


def test_the_bias_falls_with_judgement_and_is_none_from_free_from() -> None:
    assert sc.bias_weight(B.talent.bias.free_from, B) == 0.0
    assert sc.bias_weight(20.0, B) == 0.0
    assert sc.bias_weight(1.0, B) == 1.0
    assert sc.bias_weight(6.0, B) > sc.bias_weight(15.0, B) > 0.0


def test_a_report_is_drawn_once_on_the_scouts_and_persons_key() -> None:
    state, scout_id, pid = _watched(8.0, 1)
    report = state.talent.report(scout_id, pid)
    assert report is not None
    again = sc.new_report(
        state.evolve(turn=report.created_turn),
        RngFactory(state.save_meta.master_seed),
        state.person(scout_id),
        state.person(pid),
        1,
        B,
        D,
    )
    assert (again.bias_pa, again.bias_skill) == (report.bias_pa, report.bias_skill)
    assert [r.offset for _, r in again.attributes] == [r.offset for _, r in report.attributes]
    later, _, _ = _watched(8.0, 4)
    assert later.talent.report(scout_id, pid) is not None
    assert later.talent.report(scout_id, pid).bias_pa == report.bias_pa  # type: ignore[union-attr]


@settings(max_examples=40, deadline=None)
@given(
    judgement=st.floats(1, 20),
    months=st.integers(0, 40),
    true=st.floats(10, 200),
    bias=st.floats(-60, 60),
)
def test_a_report_range_is_ordered_and_on_scale(
    judgement: float, months: int, true: float, bias: float
) -> None:
    state, scout_id = _scouted(judgement)
    pid, ids = state.next_ids.take("person")
    person = replace(make_person(LOADED, pid), potential_ability=true)
    state = with_person(state.evolve(next_ids=ids), person)
    report = replace(
        sc.new_report(state, RngFactory(1), state.person(scout_id), person, 1, B, D),
        bias_pa=bias,
    )
    a = state.talent.assignment(scout_id)
    assert a is not None
    for _ in range(months):
        report = sc.watch_month(report, judgement, a.specialism, state.turn, B, D)
    lo, hi = sc.report_range(person, report, PA_KEY, B)
    assert 10 <= lo <= hi <= 200
    for key in D.skill_keys:
        slo, shi = sc.report_range(person, report, key, B)
        assert 1 <= slo <= shi <= 20


def test_approaching_makes_a_candidate_on_a_closed_one_person_search() -> None:
    state, _scout_id, pid = _watched(16.0, 2)
    founder = state.founder_of(1)
    assert founder is not None
    out = _apply(state, ApproachProspect(founder.id, pid))
    candidate = out.candidate(pid)
    assert candidate is not None and candidate.company_id == 1
    search = next(s for s in out.searches if s.id == candidate.search_id)
    assert search.status == "closed"
    employed = state.employment_of(pid)
    assert candidate.channel == ("poach" if employed is not None else "network")
    entry = out.talent.entry(1, pid)
    assert entry is not None and entry.approached_turn == out.turn
    with pytest.raises(InvalidActionError):
        _apply(out, ApproachProspect(founder.id, pid))


def test_a_scout_watches_at_most_capacity_people() -> None:
    state, scout_id = _scouted(16.0, 20.0)
    for _ in range(8):
        state = _month(state)
    founder = state.founder_of(1)
    assert founder is not None
    cap = B.talent.scout.capacity
    entries = state.talent.pool
    assert len(entries) > cap
    for e in entries[:cap]:
        state = _apply(state, Shortlist(founder.id, e.person_id))
        state = _apply(state, Watch(founder.id, scout_id, e.person_id))
    extra = entries[cap]
    state = _apply(state, Shortlist(founder.id, extra.person_id))
    with pytest.raises(InvalidActionError):
        _apply(state, Watch(founder.id, scout_id, extra.person_id))


def test_unshortlisted_entries_leave_after_their_months_and_take_generated_people() -> None:
    state, _ = _scouted()
    state = _month(state)
    first = [e.person_id for e in state.talent.pool if e.source == "freelancer"]
    for _ in range(B.talent.pool.listed_months + 1):
        state = _month(state)
    ids = {p.id for p in state.people}
    pool_ids = {e.person_id for e in state.talent.pool}
    for pid in first:
        assert pid not in pool_ids
        assert pid not in ids
        assert state.reveal(1, pid) is None


# --- 69.2: a scout looks before bringing anyone in (Reece, 2026-12-19) ---------------------------


def _balance(looks: int) -> Balance:
    find = B.talent.find.model_copy(update={"looks": looks})
    return B.model_copy(update={"talent": B.talent.model_copy(update={"find": find})})


def _looks(judgement: float, looks: int, seed: int = 3) -> tuple[Person, list[Person]]:
    """The find of `looks` people, and the same people drawn again without the reads."""
    balance = _balance(looks)
    scout = _with_judgement(make_person(LOADED, 9, role=sc.SCOUT_ROLE), judgement)
    role = D.role("software_engineer")
    rng = RngFactory(seed)
    find = sc.best_look(
        rng.stream(0, "misc", 1), scout, role, "junior", "north_america", 50, 0, balance, D
    )
    gen = rng.stream(0, "misc", 1)
    seen = []
    for _ in range(looks):
        seen.append(
            generate_person(gen, D, balance, 0, role, "junior", "north_america", person_id=50)
        )
        if looks > 1:
            gen.normal(0.0, 1.0)  # the read's draw, in the same place
    return find, seen


def test_one_look_is_the_person_generated() -> None:
    find, (only,) = _looks(16.0, 1)
    assert find == only


def test_a_scout_without_bias_brings_in_the_best_potential_of_their_looks() -> None:
    find, seen = _looks(20.0, 6)  # judgement 20: w = 0, the read is the truth
    assert find.potential_ability == max(p.potential_ability for p in seen)


@given(seed=st.integers(0, 10_000), judgement=st.floats(1.0, 20.0))
@settings(max_examples=25, deadline=None)
def test_a_find_is_one_of_the_people_looked_at_and_is_repeatable(
    seed: int, judgement: float
) -> None:
    find, seen = _looks(judgement, 4, seed)
    assert find in seen
    assert _looks(judgement, 4, seed)[0] == find
