"""M76's readings of formulas.md 70.6 (nightly; tst.balance.m76): in 15-year Holiday campaigns
over seeds 1-10 every area left without an owner reaches Needs you the same month, at least 80%
of stops are a health rule or a decision, and a named deputy leaves no gap. The full run is
`python -m tst.balance.m76`, printed in the brief."""

from __future__ import annotations

import os

import pytest

from tst.balance import m76


@pytest.mark.nightly
def test_70_6_the_game_speaks_up_targets() -> None:
    jobs = int(os.environ.get("TST_BALANCE_JOBS", str(os.cpu_count() or 1)))
    runs = m76.run(jobs=jobs)
    text = m76.report(runs)
    print(text)
    assert len(runs) == len(m76.SEEDS) * len(m76.ARMS), text
    assert all(m76.met(runs).values()), text
