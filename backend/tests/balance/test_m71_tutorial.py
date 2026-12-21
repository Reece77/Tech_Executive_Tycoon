"""M71 sub-task 3 (nightly; playtest 7, card 1): chapter 3 "was won in 8 months, and the rival
never visibly acted". With the rival's price war held to the deadline and the goal at three
times the start's customers, a sensible player (and the coached one) needs at least 18 months:
every win on seeds 1-10 is in June 2014 or later (the chapter starts in January 2013)."""

from __future__ import annotations

import os

import pytest

from tst.balance import m65
from tst.sim.calendar import ym_to_turn

START = ym_to_turn(2013, 1)
MIN_MONTHS = 18  # the brief's floor for a sensible script


@pytest.mark.nightly
def test_chapter_three_takes_at_least_18_months() -> None:
    jobs = int(os.environ.get("TST_BALANCE_JOBS", str(os.cpu_count() or 1)))
    runs = m65.run_table(keys=("rival_war",), scripts=("sensible", "coached"), workers=jobs)
    report = m65.report(runs)
    wins = [r for r in runs if r.result == "success"]
    assert len(wins) >= 18, report  # 9 of 10 seeds for each script (M65's target)
    for r in wins:
        assert r.result_turn is not None
        assert r.result_turn - START + 1 >= MIN_MONTHS, (r.script, r.seed, report)
