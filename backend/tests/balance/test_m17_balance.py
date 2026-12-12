"""docs/formulas.md 33.6 targets (M17), nightly; tools/m17_targets.py prints the same. Values
recorded in docs/balance-targets.md (M17) and the M17 brief. Target 6 is the golden snapshots."""

from __future__ import annotations

import pytest

from tests.balance.judging import judge
from tst.balance import m17
from tst.balance.known_misses import Reading


@pytest.mark.nightly
def test_33_6_targets() -> None:
    r = m17.run(m17.SEEDS)
    print(m17.report(r))
    assert r.mismatches == 0  # target 1 (the API half: tests/integration/test_api_commodities.py)
    assert 0.03 <= r.phone.rise <= 0.08  # target 2
    hedge = min(h.gap for h in r.hedges)  # target 3, a row from M67 (sub-task 6)
    cheapest = min(r.power.values())
    assert cheapest <= 0.85 and r.power["north_america"] == 1.0  # target 4
    shocked = m17.shocked_seeds(r)  # target 5: 6-10 seeds of 10 for every good
    assert all(n <= 10 for n in shocked.values())
    fewest = min(shocked.values())
    assert max(max(f.longest_above.values()) for f in r.futures) <= 36
    low = ", ".join(f"{k} {n}" for k, n in sorted(shocked.items()) if n < 6)
    judge(
        [
            Reading("M17.T3", hedge >= 0.03, 0.03 - hedge, f"smallest gap {hedge:.2%}"),
            Reading("M17.T5", fewest >= 6, 6.0 - fewest, f"fewest {fewest}/10 ({low})"),
        ]
    )
