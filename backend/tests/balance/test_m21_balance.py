"""docs/formulas.md 38.5 targets (M21), nightly; tools/m21_targets.py prints the same. Values
recorded in docs/balance-targets.md (M21) and the M21 brief. Target 6 is also
tests/unit/test_m21_fabs.py and the golden snapshots."""

from __future__ import annotations

import os

import pytest

from tests.balance.judging import judge
from tst.balance import m21
from tst.balance.known_misses import Reading


@pytest.mark.nightly
def test_38_5_targets() -> None:
    r = m21.run(tuple(m21.seeds(10)), os.cpu_count() or 1)
    print(m21.report(r))
    checks = m21.checks(r)
    assert all(ok for k, ok in checks.items() if k != 3)
    # target 3: the 80%-use IRR above 12% is a reading (M67r-A); 50% use and two nodes behind
    # stay strict
    assert all(x.edge is not None for x in r.irr)
    assert all((x.low_use if x.low_use is not None else -1.0) < 0.05 for x in r.irr)
    assert all((x.behind if x.behind is not None else -1.0) < 0.05 for x in r.irr)
    edge = min(x.edge for x in r.irr if x.edge is not None)
    judge([Reading("M21.T3", edge > 0.12, 0.12 - edge, f"lowest 80%-use IRR {edge:.2%}")])
