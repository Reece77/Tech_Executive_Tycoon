"""M63 sub-tasks 1-2 (docs/formulas.md 68.1, 68.3, 68.8): ambitions are drawn once from stream
`careers` at turn 0 and are the same whenever first needed; each ambition's satisfaction and
W_amb stay within their bounds; the careers phase keeps records for the player's people only;
every morale change of the player's people has a reason, and the top reasons rank by size."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from tests.helpers import fresh_game, make_person, with_employee
from tst.loader import load_all
from tst.sim.people import ambitions as amb
from tst.sim.people.career_phase import careers_month
from tst.sim.people.careers import CareerRecord, ReasonEntry, ReasonLog
from tst.sim.people.careers_config import AMBITIONS
from tst.sim.people.reasons import add_reasons, drift_key, top_reasons
from tst.sim.rng import RngFactory
from tst.sim.state import GameState

LOADED = load_all(Path(__file__).resolve().parents[2] / "data")
B = LOADED.balance
CAREERS_DIGEST = "9923c3b270823b61f1d9b59a80d14ca9d408012102d4a0baf4814be162d06aef"


def _staffed(level: str = "mid") -> tuple[GameState, int]:
    state = replace(fresh_game(LOADED), turn=24)
    pid, ids = state.next_ids.take("person")
    state = replace(state, next_ids=ids)
    state = with_employee(LOADED, state, make_person(LOADED, pid, level=level), 10_000_000)
    return state, pid


def _digest() -> str:
    h = hashlib.sha256()
    for seed in (0, 42, 2**64 - 1):
        rng = RngFactory(seed)
        for key in ((0, 1), (0, 5_000_001), (1, 7, 30, 1), (2, 1_000_001, 7, 30)):
            g = rng.stream(0, "careers", *key)
            h.update(g.integers(0, 2**63, size=3, dtype="int64").tobytes())
    return h.hexdigest()


def test_the_careers_stream_is_pinned() -> None:
    """Stream `careers` (78) never changes its draws (ADR-0013)."""
    assert _digest() == CAREERS_DIGEST


def test_ambitions_are_one_or_two_known_kinds_and_seeded() -> None:
    person = make_person(LOADED, 7)
    rng = RngFactory(11)
    first = amb.draw_ambitions(person, 28, rng, B.careers.ambitions)
    assert first == amb.draw_ambitions(person, 28, RngFactory(11), B.careers.ambitions)
    assert 1 <= len(first) <= 2 and set(first) <= set(AMBITIONS)
    assert len(set(first)) == len(first)
    counts = {
        len(amb.draw_ambitions(make_person(LOADED, i), 35, rng, B.careers.ambitions))
        for i in range(1, 60)
    }
    assert counts == {1, 2}  # second_chance 0.5 gives both


def test_career_stage_moves_the_weights() -> None:
    person = make_person(LOADED, 9)
    cfg = B.careers.ambitions
    early = amb.weights(person, 24, cfg)
    late = amb.weights(person, 55, cfg)
    i = AMBITIONS.index("learning")
    j = AMBITIONS.index("stability")
    assert early[i] > late[i] and late[j] > early[j]


def test_a_stored_record_and_the_pure_draw_agree() -> None:
    """68.1: the draw is at turn 0 from the person's own key, so the careers phase stores
    what a contract talk reads before then; an old save's other draws do not move."""
    state, pid = _staffed()
    rng = RngFactory(state.save_meta.master_seed)
    pure = amb.ambitions_of(state, pid, rng, B)
    after, _ = careers_month(state, rng, B, LOADED.game_data)
    record = after.careers.record(pid)
    assert record is not None and record.ambitions == pure
    assert amb.ambitions_of(after, pid, rng, B) == pure


def test_records_are_for_the_players_people_only() -> None:
    state, pid = _staffed()
    after, _ = careers_month(state, RngFactory(1), B, LOADED.game_data)
    ids = {r.person_id for r in after.careers.records}
    assert pid in ids
    player = state.player.id
    assert all(state.employment_of(i).company_id == player for i in ids)  # type: ignore[union-attr]
    founder = state.founder_of(player)
    assert founder is not None and founder.id not in ids


def _facts(**kw: object) -> amb.Facts:
    base = dict(
        months_at_level=12,
        pay_ratio=1.0,
        raised_lately=False,
        months_since_launch=9,
        leads_or_remote=False,
        remote=False,
        crowded=False,
        has_mentor=False,
        ca_change=0.0,
        months_since_mark=6,
        runway_term=0.0,
    )
    base.update(kw)
    return amb.Facts(**base)  # type: ignore[arg-type]


def test_satisfaction_follows_the_table() -> None:
    assert amb.satisfaction("title", _facts(months_at_level=0), B) == 1
    assert amb.satisfaction("title", _facts(months_at_level=24), B) == 0
    assert amb.satisfaction("title", _facts(months_at_level=60), B) == -1
    assert amb.satisfaction("money", _facts(pay_ratio=1.2), B) == 1
    assert amb.satisfaction("money", _facts(pay_ratio=0.8), B) == -1
    assert amb.satisfaction("autonomy", _facts(leads_or_remote=True), B) == 1
    assert amb.satisfaction("learning", _facts(has_mentor=True), B) == 1
    assert amb.satisfaction("learning", _facts(months_since_mark=1), B) == 0
    assert amb.satisfaction("stability", _facts(runway_term=-3.0), B) == -1
    assert amb.satisfaction("family_time", _facts(remote=True), B) == 1


@settings(max_examples=150, deadline=None)
@given(
    kinds=st.lists(st.sampled_from(AMBITIONS), min_size=1, max_size=2, unique=True),
    months=st.integers(0, 400),
    ratio=st.floats(0.1, 4.0),
    launch=st.integers(0, 400),
    ca=st.floats(-50, 50),
    mark=st.integers(0, 40),
    runway=st.floats(-20, 20),
    flags=st.tuples(st.booleans(), st.booleans(), st.booleans(), st.booleans(), st.booleans()),
)
def test_w_amb_stays_within_its_cap(
    kinds: list[str],
    months: int,
    ratio: float,
    launch: int,
    ca: float,
    mark: int,
    runway: float,
    flags: tuple[bool, bool, bool, bool, bool],
) -> None:
    f = _facts(
        months_at_level=months,
        pay_ratio=ratio,
        raised_lately=flags[0],
        months_since_launch=launch,
        leads_or_remote=flags[1],
        remote=flags[2],
        crowded=flags[3],
        has_mentor=flags[4],
        ca_change=ca,
        months_since_mark=mark,
        runway_term=runway,
    )
    for k in kinds:
        assert -1 <= amb.satisfaction(k, f, B) <= 1
    value, key = amb.ambition_term(tuple(kinds), f, B)
    assert abs(value) <= B.careers.morale.cap
    assert key in ("", *kinds)


def test_drift_is_put_down_to_its_largest_term_of_its_sign() -> None:
    terms = {"pay": -4.0, "manager": 2.0, "ambitions": -6.0}
    assert drift_key(terms, "title", -1.0) == "ambition:title"
    assert drift_key(terms, "title", 1.0) == "manager"
    assert drift_key({"pay": 0.0}, "", 0.5) == "mood"


def test_reasons_keep_two_years_and_rank_by_size() -> None:
    state, pid = _staffed()
    old = ReasonLog(pid, (ReasonEntry(state.turn - 30, "pay", -5.0),))
    state = state.evolve(careers=replace(state.careers, reasons=(old,)))
    state = add_reasons(
        state, [(pid, "manager", -2.0), (pid, "pay", 1.0), (pid, "fit", 0.1)], B
    )
    log = state.careers.reason_log(pid)
    assert log is not None
    assert [e.key for e in log.entries] == ["manager", "pay"]  # trimmed; 0.1 under the floor
    assert top_reasons(log, state.turn, 12, 3) == (("manager", -2.0), ("pay", 1.0))


def test_a_month_of_play_records_reasons_for_the_players_people() -> None:
    from tst.balance.game import start_game
    from tst.balance.report import SCENARIO

    game = start_game(LOADED, 1, SCENARIO)
    from tst.balance.m30 import strategy

    script = strategy("research_heavy")
    for _ in range(6):
        script(game)
        game.turn()
    state = game.state
    assert state.careers.records
    staff = {r.person_id for r in state.careers.records}
    assert {log.person_id for log in state.careers.reasons} <= staff
    assert any(log.entries for log in state.careers.reasons)


def test_a_record_reads_the_level_it_was_made_at() -> None:
    state, pid = _staffed("junior")
    after, _ = careers_month(state, RngFactory(2), B, LOADED.game_data)
    r = after.careers.record(pid)
    assert isinstance(r, CareerRecord) and r.level == "junior"
