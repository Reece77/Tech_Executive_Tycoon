"""M75 (docs/formulas.md 69.3; Reece, 2026-12-26: "Never exact"): however long a scout watches
someone, their report shows a range and a confidence below 100%. The minimum half-widths are
applied when the report is read, so the stored ones are untouched; a company's own long-serving
employees still become exact (ADR-0007)."""

from __future__ import annotations

from dataclasses import replace
from functools import cache
from pathlib import Path

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from tests.helpers import fresh_game, make_person, with_employee
from tst.loader import load_all
from tst.sim.hiring.phases import employed_month
from tst.sim.people.models import PA_KEY, Person
from tst.sim.people.reveal import new_reveal_state, revealed_range
from tst.sim.rng import RngFactory
from tst.sim.scale import ABILITY_MAX, ABILITY_MIN, ATTR_MAX, ATTR_MIN, EXACT_HALF_WIDTH
from tst.sim.state import GameState, with_reveal
from tst.sim.talent import scouts as sc
from tst.sim.talent.config import FAMILIES, ReportBalance
from tst.sim.talent.models import Report

LOADED = load_all(Path(__file__).resolve().parents[2] / "data")
B, D = LOADED.balance, LOADED.game_data
MOST = 88  # percent: 1 - 8 / 66, the brief's confidence ceiling
LONG = 600  # watched months, fifty years


@cache
def _state() -> GameState:
    return fresh_game(LOADED)


def _person(pa: float, skill: float) -> Person:
    person = make_person(LOADED, 900)
    skills = person.skills.updated(dict.fromkeys(D.skill_keys, skill))
    return replace(person, potential_ability=pa, skills=skills)


def _report(person: Person, judgement: float, seed: int, months: int) -> Report:
    scout = make_person(LOADED, 901, role=sc.SCOUT_ROLE)
    scout = replace(scout, skills=scout.skills.updated({sc.JUDGEMENT: judgement}))
    report = sc.new_report(_state(), RngFactory(seed), scout, person, 1, B, D)
    for _ in range(months):
        report = sc.watch_month(report, judgement, FAMILIES[0], 0, B, D)
    return report


@settings(max_examples=60, deadline=None)
@example(judgement=20.0, pa=ABILITY_MAX, skill=ATTR_MAX, bias=0.0, months=LONG, seed=1)
@example(judgement=20.0, pa=ABILITY_MIN, skill=ATTR_MIN, bias=0.0, months=LONG, seed=1)
@example(judgement=1.0, pa=ABILITY_MAX, skill=ATTR_MAX, bias=3.0, months=LONG, seed=1)
@example(judgement=1.0, pa=ABILITY_MIN, skill=ATTR_MIN, bias=-3.0, months=LONG, seed=1)
@given(
    judgement=st.floats(ATTR_MIN, ATTR_MAX),
    pa=st.floats(ABILITY_MIN, ABILITY_MAX),
    skill=st.floats(ATTR_MIN, ATTR_MAX),
    bias=st.floats(-4, 4),
    months=st.integers(0, LONG),
    seed=st.integers(1, 1000),
)
def test_no_report_is_ever_exact(
    judgement: float, pa: float, skill: float, bias: float, months: int, seed: int
) -> None:
    """`bias` in standard deviations, whatever the judgement: wider than a real report's."""
    person = _person(pa, skill)
    b = B.talent.bias
    report = replace(
        _report(person, judgement, seed, months),
        bias_pa=bias * b.pa_sd,
        bias_skill=bias * b.skill_sd,
    )
    lo, hi = sc.report_range(person, report, PA_KEY, B)
    assert ABILITY_MIN <= lo < hi <= ABILITY_MAX
    for key in D.skill_keys:
        slo, shi = sc.report_range(person, report, key, B)
        assert ATTR_MIN <= slo < shi <= ATTR_MAX
    assert 0 <= sc.confidence(report, B) <= MOST


@settings(max_examples=40, deadline=None)
@given(
    judgement=st.floats(B.talent.bias.free_from, ATTR_MAX),
    pa=st.floats(ABILITY_MIN, ABILITY_MAX),
    skill=st.floats(ATTR_MIN, ATTR_MAX),
    months=st.integers(0, LONG),
    seed=st.integers(1, 1000),
)
def test_an_unbiased_scouts_range_holds_the_true_value(
    judgement: float, pa: float, skill: float, months: int, seed: int
) -> None:
    person = _person(pa, skill)
    report = _report(person, judgement, seed, months)
    assert report.bias_pa == report.bias_skill == 0.0
    lo, hi = sc.report_range(person, report, PA_KEY, B)
    assert lo <= pa <= hi
    for key in D.skill_keys:
        slo, shi = sc.report_range(person, report, key, B)
        assert slo <= skill <= shi


def test_a_long_watch_ends_at_the_minimum_and_keeps_the_stored_width() -> None:
    """The playtest's case: a true 146 read as "146" at 100%."""
    person = _person(146.0, 6.0)
    report = _report(person, 20.0, 3, 120)
    assert report.record(PA_KEY).hw < EXACT_HALF_WIDTH  # stored: narrowed as before
    lo, hi = sc.report_range(person, report, PA_KEY, B)
    assert 2 * B.talent.report.min_hw_pa <= hi - lo <= 2 * B.talent.report.min_hw_pa + 2
    for key in D.skill_keys:
        assert report.record(key).hw < EXACT_HALF_WIDTH
        slo, shi = sc.report_range(person, report, key, B)
        assert shi - slo in (2, 3)
    assert sc.confidence(report, B) == MOST


def test_an_early_report_reads_as_before() -> None:
    """Above the minimum nothing changes: the shown half-width is the stored one."""
    report = _report(_person(120.0, 10.0), 10.0, 3, 1)
    for key, rec in report.attributes:
        assert sc.shown_hw(report, key, B) == rec.hw


@pytest.mark.parametrize("key", ["min_hw_pa", "min_hw_skill"])
def test_no_setting_brings_exact_reports_back(key: str) -> None:
    raw = B.talent.report.model_dump()
    ReportBalance.model_validate({**raw, key: EXACT_HALF_WIDTH})
    with pytest.raises(ValidationError):
        ReportBalance.model_validate({**raw, key: EXACT_HALF_WIDTH - 0.01})


def test_own_staff_of_long_tenure_still_become_exact() -> None:
    state = fresh_game(LOADED)
    person = make_person(LOADED, 2)
    state = with_employee(LOADED, state, person, 9_000_000)
    reveal = new_reveal_state(
        observer_company_id=1,
        person=person,
        turn=0,
        rng=RngFactory(1),
        data=D,
        balance=B,
        knows_exactly=False,
    )
    state = with_reveal(state, reveal)
    for turn in range(1, 121):
        state = employed_month(replace(state, turn=turn), B, D)
    after = state.reveal(1, person.id)
    assert after is not None
    for key in D.skill_keys:
        lo, hi = revealed_range(person, after, key)
        assert lo == hi == round(person.skills[key])
