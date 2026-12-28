"""M77's 71.7 targets 1-4 (nightly; tst.balance.m77): every refusal names its reason, a player who
meets the year's expectations stays above the IPO's line, a release fee halves the seeds on which
a rival takes a key person, and the median team shows a chemistry effect. Target 5 is the v2-v8
suites. The full run is `python -m tst.balance.m77`, printed in the brief."""

from __future__ import annotations

import os

import pytest

from tst.balance import m77


@pytest.mark.nightly
def test_71_7_targets_1_to_4() -> None:
    jobs = int(os.environ.get("TST_BALANCE_JOBS", str(os.cpu_count() or 1)))
    results = m77.run(m77.SEEDS, jobs)
    print(m77.report(results))
    assert all(m77.met(results).values()), m77.report(results)
