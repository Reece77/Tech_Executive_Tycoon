"""M50's 60.3 targets 2-3 (nightly; tst.balance.m50), on seeds 1-10: the 2008 crisis is felt
from a January 2008 start and the dated arrivals land on time, each reading within its band.
Target 1 is M50's own determinism and fixture tests; target 4 (V1 from 2008) is reported, as
M50's decision 15 records (its research_heavy wins are V2.wins' known miss). M57r-B (review 10
item 27): these printed and exited 0, with no test. M67r-B (ruling 7): an unmeasurable row
fails."""

from __future__ import annotations

import os
from math import inf

import pytest

from tst.balance import m50
from tst.balance.known_misses import Reading, known_text, verdict


def judge(r: m50.Reading) -> Reading:
    """A reading as the known-miss list judges it: the rounds clause by its score against
    M50.T2.rounds, any other miss with no score, and an unmeasurable row (value or verdict
    None) as a failure no bound covers (ruling 7)."""
    if r.ok is None or r.value is None:
        return Reading(r.target, False, inf, "unmeasurable")
    if r.measure.startswith("startup rounds"):
        return Reading("M50.T2.rounds", r.ok, m50.SCARCER - r.value)
    if r.measure.startswith("short-runway"):  # M67r-B: its own row, bounded at M57's 0.28x
        return Reading("M50.T2.failures", r.ok, m50.FAIL_RATIO - r.value)
    return Reading(r.target, r.ok, inf)


@pytest.mark.nightly
def test_60_3_targets_2_and_3() -> None:
    jobs = int(os.environ.get("TST_BALANCE_JOBS", str(os.cpu_count() or 1)))
    runs = m50.worlds(m50.SEEDS, jobs)
    readings = m50.crisis_readings(runs) + m50.arrival_readings(runs)
    text = m50.table(readings)
    print(text)
    assert readings
    # M61 (Reece, 2026-12-02): the crisis-rounds reading is judged against its known miss
    # (M50.T2.rounds); every other reading must hold. M67r-B (review 11 ruling 7): an
    # unmeasurable reading ("-", no ratio) fails like a miss beyond every bound
    judged = [judge(r) for r in readings]
    failed = [r for r in judged if verdict(r) == "fail"]
    assert not failed, text
    if any(verdict(r) == "known" for r in judged):
        pytest.xfail(known_text(judged))  # M67r-B: with each reading


def test_an_unmeasurable_row_fails() -> None:
    """Review 11 ruling 7 (item 23): the failures clause printed "-" on seeds 1-10 and was
    dropped, so the test passed without it. It now fails, as does a rounds row with no
    attempts. M73 closed M50.T2.rounds, so any measured rounds reading under 40% fails too."""
    gone = m50.Reading("60.3 T2", "short-runway startups failing (x)", None, ">= 2x", None)
    assert verdict(judge(gone)) == "fail"
    rounds = m50.Reading("60.3 T2", "startup rounds closed per attempt", None, ">= 40%", None)
    assert verdict(judge(rounds)) == "fail"
    held = m50.Reading("60.3 T2", "startup rounds closed per attempt", -0.07, ">= 40%", False)
    assert verdict(judge(held)) == "fail"
    # M73: M50.T2.failures is bounded at its 0.294x reading (M67r-A: 0x), so a reading at the
    # bound stays a known miss and 0x fails
    at = m50.Reading("60.3 T2", "short-runway startups failing (x)", 0.294, ">= 2x", False)
    assert verdict(judge(at)) == "known"
    none = m50.Reading("60.3 T2", "short-runway startups failing (x)", 0.0, ">= 2x", False)
    assert verdict(judge(none)) == "fail"
    worse = m50.Reading("60.3 T2", "startup rounds closed per attempt", -0.34, ">= 40%", False)
    assert verdict(judge(worse)) == "fail"
    missed = m50.Reading("60.3 T3", "category sizes", 0.5, "0.9-1.1x", False)
    assert verdict(judge(missed)) == "fail"
    met = m50.Reading("60.3 T3", "category sizes", 1.0, "0.9-1.1x", True)
    assert verdict(judge(met)) == "ok"
