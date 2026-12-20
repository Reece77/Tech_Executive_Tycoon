"""M70's readings of 69.10 targets 1-4 (nightly; tst.balance.m70): a good scout's hires beat job
posts' at the same salaries, a weak scout's top recommendation is often wrong, a top-tier careers
partnership from 2012 puts own graduates in the top 10 by 2025, and a training budget closes at
least half a senior hire's gap for less, over seeds 1-10 of the steady script. The full run is
`python -m tst.balance.m70`, printed in the brief."""

from __future__ import annotations

import os

import pytest

from tests.balance.judging import judge
from tst.balance import m70
from tst.balance.known_misses import Reading


@pytest.mark.nightly
def test_69_10_the_talent_pipeline_targets() -> None:
    jobs = int(os.environ.get("TST_BALANCE_JOBS", str(os.cpu_count() or 1)))
    runs = m70.run(jobs=jobs)
    text = m70.report(runs)
    print(text)
    met = m70.met(runs)
    assert met["t1"] and met["t3"] and met["t4"], text
    # target 2 is judged against known_misses.py (M72: its dated world moves the reading); the score
    # is the share short of T2_WRONG, at the report's precision
    s2, n2 = m70.t2(runs)
    detail = "n/a" if s2 is None else f"{s2:.0%} of {n2} months"
    score = 1.0 if s2 is None else round(m70.T2_WRONG - s2, 3)
    judge([Reading("M70.T2", met["t2"], score, detail)])
