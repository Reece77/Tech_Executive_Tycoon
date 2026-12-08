"""M62's targets (docs/formulas.md 67.8; tst.balance.m62), nightly on seeds 1-10: rivals'
strategies diverge in price and research (T1), a sustained undercut draws a price war (T2), a
hostile bid is remembered (T3), and average analysts read a rival's strategy fairly and weak
ones worse (T4). M67r-B (review 11 item 23): these were printed by tools/m62_targets.py only,
with no test. A miss is judged by the known-miss list; none is recorded."""

from __future__ import annotations

import os

import pytest

from tst.balance import m62
from tst.balance.known_misses import Reading, verdict


@pytest.mark.nightly
def test_67_8_targets_1_to_4() -> None:
    jobs = int(os.environ.get("TST_BALANCE_JOBS", str(os.cpu_count() or 1)))
    results = m62.run(m62.SEEDS, workers=jobs)
    found = m62.targets(results)
    text = "\n".join(str(t) for t in found)
    print(text)
    assert [t.key for t in found] == [
        "M62.T1.price",
        "M62.T1.research",
        "M62.T2",
        "M62.T3",
        "M62.T4",
    ]
    failed = [t for t in found if verdict(Reading(t.key, t.ok, float("inf"))) == "fail"]
    assert not failed, text
