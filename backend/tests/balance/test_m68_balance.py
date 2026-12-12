"""M68's readings of 68.9 targets 3 and 5 for v7's sensible player (nightly; tst.balance.m68):
the mentor pairs the sensible step makes itself grow their mentees at least 20% faster than the
same people unpaired, over every founder-played strategy on seeds 1-10, and every strategy's
contract talks (renewals, raise answers, counters, closed by Skip) land within 10% of market
value on median. The full run is `python -m tst.balance.m68`, printed in the brief."""

from __future__ import annotations

import os

import pytest

from tst.balance import m68


@pytest.mark.nightly
def test_68_9_sensible_mentoring_and_talks() -> None:
    jobs = int(os.environ.get("TST_BALANCE_JOBS", str(os.cpu_count() or 1)))
    runs = m68.run(jobs=jobs)
    text = m68.report(runs)
    print(text)
    assert m68.met(runs), text
