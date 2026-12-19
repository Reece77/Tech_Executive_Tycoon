"""M70's readings of 69.10 targets 1-4 (nightly; tst.balance.m70): a good scout's hires beat job
posts' at the same salaries, a weak scout's top recommendation is often wrong, a top-tier careers
partnership from 2012 puts own graduates in the top 10 by 2025, and a training budget closes at
least half a senior hire's gap for less, over seeds 1-10 of the steady script. The full run is
`python -m tst.balance.m70`, printed in the brief."""

from __future__ import annotations

import os

import pytest

from tst.balance import m70


@pytest.mark.nightly
def test_69_10_the_talent_pipeline_targets() -> None:
    jobs = int(os.environ.get("TST_BALANCE_JOBS", str(os.cpu_count() or 1)))
    runs = m70.run(jobs=jobs)
    text = m70.report(runs)
    print(text)
    assert all(m70.met(runs).values()), text
