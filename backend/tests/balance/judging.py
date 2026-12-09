"""Judging a nightly test's readings against tst/balance/known_misses.py (M67r-A): a reading that
misses beyond its row's bound, or misses with no row, fails; a known miss within its bound is a
non-strict xfail whose message carries every known reading. Call it after the test's strict
assertions, so they still fail on their own."""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from tst.balance.known_misses import Reading, known_text, verdict


def judge(readings: Sequence[Reading]) -> None:
    failed = [
        f"{r.target}: {r.detail} (score {r.score:.4f})" for r in readings if verdict(r) == "fail"
    ]
    assert not failed, "; ".join(failed)
    known = [r for r in readings if verdict(r) == "known"]
    if known:
        pytest.xfail(known_text(known))
