"""M63's 68.9 targets 1-5 (nightly; tst.balance.m63): people leave for reasons, a broken promise
doubles a key person's leaving rate, a good mentor pair grows a junior at least 20% faster,
chemistry stays within +/- 10% and contract talks land within 10% of market value. Target 6 is
the v2-v6 suites. The full run is `python -m tst.balance.m63`, printed in the brief."""

from __future__ import annotations

import os

import pytest

from tst.balance import m63


@pytest.mark.nightly
def test_68_9_targets_1_to_5() -> None:
    jobs = int(os.environ.get("TST_BALANCE_JOBS", str(os.cpu_count() or 1)))
    results = m63.run(m63.SEEDS, jobs)
    print(m63.report(results))
    assert all(m63.met(results).values()), m63.report(results)
