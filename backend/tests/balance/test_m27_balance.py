"""docs/formulas.md 40.10 targets 1-5 (M27a), nightly; tools/m27_targets.py prints the same.
Values recorded in the M27a brief and docs/balance-targets.md."""

from __future__ import annotations

import os

import pytest

from tst.balance import m27
from tst.balance.known_misses import Reading, known_text, verdict


@pytest.mark.nightly
def test_40_10_targets() -> None:
    jobs = int(os.environ.get("TST_BALANCE_JOBS", str(os.cpu_count() or 1)))
    results = m27.run(m27.SEEDS, jobs)
    print(m27.report(results))
    assert len(m27.arm(results, "spread")) >= 7  # enough seeds reach stage 3
    # automate everything works; review 12 ruling 1 (M71r-A): a row, its score the distance
    # outside the band
    t1 = m27.target_1(results)
    t1_row = Reading(
        "M27.T1",
        m27.T1_LOW <= t1 <= m27.T1_HIGH,
        max(m27.T1_LOW - t1, t1 - m27.T1_HIGH),
        f"{t1:.3f}x",
    )
    assert verdict(t1_row) != "fail", f"M27.T1: {t1_row.detail}"
    arr, mistakes = m27.target_2(results)
    assert arr <= m27.T2_BELOW and mistakes >= m27.T2_MISTAKES  # staff matter
    assert m27.target_3(results) <= m27.T3_BELOW  # workload matters
    proposals, other = m27.target_4(results)
    assert proposals <= m27.T4_PROPOSALS and other <= m27.T4_OTHER  # the inbox stays calm
    assert m27.target_5(results) >= m27.T5_UNSPENT  # founder energy
    if verdict(t1_row) == "known":
        pytest.xfail(known_text([t1_row]))
