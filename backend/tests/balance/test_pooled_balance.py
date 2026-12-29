"""The 30-year targets judged on seeds 1-30 together (Reece, 2026-12-28): V4.T1 (formulas 51),
V5.T1 (49) and I3 (43). Weekly, on the runs the v4 and v5 shards played: TST_V4_LOAD and
TST_V5_LOAD name the saved files (`make weekly-pooled`). I3 reads v4's runs: v4 plays v3's
strategies as v3 does, the same script, seed and months. A recorded known miss xfails."""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path

import pytest

from tst.balance import v3, v4, v5
from tst.balance.known_misses import known_text, verdict
from tst.balance.report import POOLED_SEEDS, Row, table


def _files(name: str) -> list[Path]:
    files = [Path(f) for f in os.environ.get(name, "").split()]
    assert files, f"{name} names no saved runs: play the shards first (make weekly-pooled)"
    return files


def _complete(jobs: list[tuple[str, int]], names: Sequence[str]) -> None:
    """Every strategy on every pooled seed, once: a lost half must not judge fewer seeds."""
    plan = {(s, seed) for s in names for seed in POOLED_SEEDS}
    assert len(jobs) == len(set(jobs)), "a run saved twice"
    assert set(jobs) == plan, (sorted(plan - set(jobs)), sorted(set(jobs) - plan))


def _check(rows: list[Row]) -> None:
    print("\n" + table(rows))
    failed = [f"{r.target} {r.measure}: {r.value} ({r.band})" for r in rows if verdict(r) == "fail"]
    assert not failed, "\n".join(failed)
    if known := known_text(rows):
        pytest.xfail(known)


@pytest.mark.weekly
def test_v4_t1_and_i3_on_thirty_seeds() -> None:
    runs = [r for f in _files("TST_V4_LOAD") for r in v4.load(f)]
    _complete([(r.strategy, r.seed) for r in runs], v4.PLAYED)
    _check([*v4.t1_rows(runs), v3.wins_row(runs, "I3", 30)])


@pytest.mark.weekly
def test_v5_t1_on_thirty_seeds() -> None:
    runs = [r for f in _files("TST_V5_LOAD") for r in v5.load(f)]
    _complete([(r.strategy, r.seed) for r in runs], v5.PLAYED)
    _check(v5.t1_rows(runs))
