"""M59b: a month guard's three runs (tests/calibration.py MonthTimes): each month reads the median
of its runs, each run adjusted by the calibration beside it, so a spike on one run is noise and a
month slow on every run is not."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests import calibration
from tests.calibration import REFERENCE_S, MonthTimes, time_months


def test_a_spike_on_one_run_does_not_decide() -> None:
    t = MonthTimes(
        runs=((0.8, 0.8, 1.9), (0.8, 1.7, 0.8), (0.9, 0.8, 0.8)),
        workloads=(REFERENCE_S, REFERENCE_S, REFERENCE_S),
    )
    assert t.months == pytest.approx([0.8, 0.8, 0.8])
    assert t.worst == pytest.approx(0.8)
    assert t.median == pytest.approx(0.8)


def test_a_month_slow_on_every_run_still_decides() -> None:
    t = MonthTimes(
        runs=((0.8, 1.2, 0.8), (0.8, 1.1, 0.9), (0.7, 1.3, 0.8)),
        workloads=(REFERENCE_S, REFERENCE_S, REFERENCE_S),
    )
    assert t.worst == pytest.approx(1.2)
    assert t.median == pytest.approx(0.8)


def test_each_run_is_adjusted_by_its_own_calibration() -> None:
    t = MonthTimes(
        runs=((2.0,), (1.0,), (1.5,)), workloads=(2 * REFERENCE_S, REFERENCE_S, 1.5 * REFERENCE_S)
    )
    assert t.months == pytest.approx([1.0])
    assert t.raw == pytest.approx([1.5])
    assert "x2.00, x1.00, x1.50" in t.note()


def test_time_months_plays_fresh_copies_and_removes_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(calibration, "calibrate", lambda: REFERENCE_S)
    made: list[Path] = []

    def copy() -> Path:
        folder = tmp_path / f"run{len(made)}"
        folder.mkdir()
        made.append(folder / "save")
        made[-1].write_text("x")
        return made[-1]

    t = time_months(copy, lambda path: [0.5, 0.6] if path.exists() else [])
    assert len(made) == 3 and not any(p.parent.exists() for p in made)
    assert t.months == pytest.approx([0.5, 0.6])
