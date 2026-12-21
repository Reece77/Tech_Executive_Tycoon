"""docs/formulas.md 21.8 targets 2, 3 and 5 (M11), nightly; tools/m11_targets.py prints the
same. Targets 1 and 4 are unit tests. Values recorded in the M11 brief and
docs/balance-targets.md."""

from __future__ import annotations

import os

import pytest

from tests.balance.judging import judge
from tst.balance import m11
from tst.balance.known_misses import Reading


@pytest.mark.nightly
def test_21_8_targets() -> None:
    jobs = int(os.environ.get("TST_BALANCE_JOBS", str(os.cpu_count() or 1)))
    results = m11.run(m11.SEEDS, jobs)
    print(m11.report(results))
    net, _, gain = m11.target_2(results)
    assert gain >= 5  # target 2's quality gain; its ARR ratio is judged last
    assert m11.target_3a(results) >= 5  # target 3
    assert m11.target_3b(results) <= 0.15
    five = m11.target_5(results)
    assert five is not None and five <= 0.7  # target 5
    # M72: target 2's net ARR ratio is judged against known_misses.py (its dated world moves
    # the reading); the score is the ratio short of 1.10, to four places
    judge([Reading("M11.T2", net >= 1.10, round(1.10 - net, 4), f"{net:.4f}")])
