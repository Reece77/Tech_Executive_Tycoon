"""M65's tutorial target (nightly; tst.balance.m65): each of the five chapters is completed by
the sensible script on at least 9 of seeds 1-10 within its deadline, and by the passive script
on none. The full run is `make`-free: `tst.balance.m65.run_table`, printed in the brief."""

from __future__ import annotations

import os

import pytest

from tst.balance import m65


@pytest.mark.nightly
def test_every_chapter_is_completable_and_none_by_waiting() -> None:
    jobs = int(os.environ.get("TST_BALANCE_JOBS", str(os.cpu_count() or 1)))
    runs = m65.run_table(workers=jobs)
    print(m65.report(runs))
    assert all(ok for *_, ok in m65.target(runs)), m65.report(runs)
