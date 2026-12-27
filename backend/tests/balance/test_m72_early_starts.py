"""M72 sub-task 5 (review 12 item 25): the early starts' targets, nightly.

M50b's 60.7 targets (the 2000 start: history holds, the bust bites, a 2000 campaign plays) and
M50c's 60.11 targets (the 1995 start: history holds, the boom lifts, the bust bites, a 1995
campaign plays) printed and exited 0 with no test (review 12 item 25). Each reading is judged
by the known-miss list (tst/balance/known_misses.py): a met reading passes, a miss within its
row's bound is an xfail carrying its reading, any other miss fails, and an unmeasurable row
fails (review 11 ruling 7). Targets 60.7 T4/60.11 T5 (2008 and 2010 games unchanged) are the
identity fixtures' tests (test_m50b_identity.py, test_m50c_identity.py).
"""

from __future__ import annotations

import os
from collections.abc import Callable
from math import inf

import pytest

from tst.balance import m50, m50b, m50c
from tst.balance.known_misses import Reading, known_text, verdict

# (reading target, the start of its measure) -> (known-miss target, score from the reading);
# a score is how far the reading sits outside its band (larger is worse)
KNOWN_ROWS: dict[tuple[str, str], tuple[str, Callable[[float], float]]] = {
    # 60.7 T2's M51 band: 3-8 of 10 sensible plans meet Survive the bust's goal (M50b decision 9)
    ("60.7 T2 (M51 band)", "sensible plan meets"): (
        "M50b.T2.goal",
        lambda won: max(3 - won, won - 8, 0.0),
    ),
    # 60.11 T1: named rivals' customers in a 1995 game over a 2000/2008 game, 0.7-1.3x (M50c
    # decision 12)
    ("60.11 T1", "named rivals' customers, Jan 2000"): (
        "M50c.T1.rivals_2000",
        lambda ratio: max(0.7 - ratio, ratio - 1.3, 0.0),
    ),
    ("60.11 T1", "named rivals' customers, Jan 2008"): (
        "M50c.T1.rivals_2008",
        lambda ratio: max(0.7 - ratio, ratio - 1.3, 0.0),
    ),
    # 60.11 T3: the loss-making 1999 lister fails by the end of 2002 on >= 6/10 (M50c decision 13)
    ("60.11 T3", "the loss-making 1999 lister"): ("M50c.T3", lambda fails: max(6 - fails, 0.0)),
}

# Rows reported, not judged (M50b decision 14, M50c decision 17): a scripted founder's
# bankruptcy ends a campaign early and is a founder's result; an exception in any campaign
# still fails the test (it propagates from the pool). The slowest month is printed: turn time
# is judged alone by `make check-timing`, not on a loaded nightly runner.
REPORTED: tuple[tuple[str, str], ...] = (
    ("60.7 T3", "2000 campaigns"),
    ("60.11 T4", "1995 campaigns"),
    ("60.11 T4", "the slowest month"),
)


def reported(r: m50.Reading) -> bool:
    return any(r.target == t and r.measure.startswith(m) for t, m in REPORTED)


def judge(r: m50.Reading) -> Reading:
    """A reading as the known-miss list judges it: a known row by its score, any other miss
    with no score, an unmeasurable row (value or verdict None) as a failure no bound covers."""
    if r.ok is None or r.value is None:
        return Reading(r.target, False, inf, "unmeasurable")
    for (target, measure), (name, score) in KNOWN_ROWS.items():
        if r.target == target and r.measure.startswith(measure):
            # the score at the table's precision: a bound is the reading as printed
            return Reading(name, r.ok, round(score(r.value), 3))
    return Reading(r.target, r.ok, inf)


def _workers() -> int:
    return int(os.environ.get("TST_BALANCE_JOBS", str(os.cpu_count() or 1)))


def _assert_held(readings: list[m50.Reading]) -> None:
    text = m50.table(readings)
    print(text)
    assert readings
    judged = [judge(r) for r in readings if not reported(r)]
    failed = [r for r in judged if verdict(r) == "fail"]
    assert not failed, text
    if any(verdict(r) == "known" for r in judged):
        pytest.xfail(known_text(judged))


@pytest.mark.nightly
def test_60_7_the_2000_start() -> None:
    """60.7 targets 1-3 on seeds 1-10 (the campaign on seeds 1-3)."""
    jobs = _workers()
    readings = m50b.history_readings(m50b.SEEDS, jobs) + m50b.bust_readings(m50b.SEEDS, jobs)
    readings += m50b.campaign_readings(workers=min(jobs, 3))[0]
    _assert_held(readings)


@pytest.mark.nightly
def test_60_11_the_1995_start() -> None:
    """60.11 targets 1-4 on seeds 1-10 (the campaign on seeds 1-3)."""
    jobs = _workers()
    readings = m50c.history_readings(m50c.SEEDS, jobs)
    readings += m50c.target_readings(m50c.SEEDS, jobs)[0]
    readings += m50c.campaign_readings()[0]
    _assert_held(readings)


def test_a_known_row_is_judged_by_its_score_and_an_unmeasurable_one_fails() -> None:
    """The judge's rules, without playing: a known row is bounded at its reading; a miss
    with no row fails (M73 closed the goal band's), as does a reading with no value."""
    goal = m50.Reading(
        "60.7 T2 (M51 band)", "sensible plan meets the scenario's goal", 10.0, "3-8", False
    )
    assert verdict(judge(goal)) == "fail"
    assert judge(goal).score == 2.0
    gone = m50.Reading("60.11 T2", "boom raiser", None, ">= 7/10", None)
    assert verdict(judge(gone)) == "fail"
    missed = m50.Reading("60.7 T2", "IPO-dependent passive plan fails", 5.0, ">= 6/10", False)
    assert verdict(judge(missed)) == "fail"
    worse = m50.Reading(
        "60.11 T1", "named rivals' customers, Jan 2008 in a 1995 game", 1.6, "0.7-1.3x", False
    )
    assert judge(worse).score == pytest.approx(0.3)
    printed = m50.Reading(
        "60.11 T1", "named rivals' customers, Jan 2000 in a 1995 game", 2.77104, "0.7-1.3x", False
    )
    assert verdict(judge(printed)) == "known"  # 1.47104 reads as 1.471, the row's bound
    assert verdict(judge(worse)) == "fail"  # beyond the row's bound
    campaign = m50.Reading(
        "60.7 T3", "2000 campaigns (steady) reaching December 2029", 1.0, "3/3", False
    )
    assert reported(campaign) and not reported(goal)
