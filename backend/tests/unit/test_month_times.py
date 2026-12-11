"""M59b: a month guard's three runs (tests/calibration.py MonthTimes): each month reads the median
of its runs, so a spike on one run is noise and a month slow on every run is not. M60c: the runs
are adjusted by one ratio, the median of every calibration sample taken around them."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests import calibration
from tests.calibration import REFERENCE_S, MonthTimes, time_months


def test_a_spike_on_one_run_does_not_decide() -> None:
    t = MonthTimes(
        runs=((0.8, 0.8, 1.9), (0.8, 1.7, 0.8), (0.9, 0.8, 0.8)),
        samples=(REFERENCE_S,) * 4,
    )
    assert t.months == pytest.approx([0.8, 0.8, 0.8])
    assert t.worst == pytest.approx(0.8)
    assert t.median == pytest.approx(0.8)


def test_a_month_slow_on_every_run_still_decides() -> None:
    t = MonthTimes(
        runs=((0.8, 1.2, 0.8), (0.8, 1.1, 0.9), (0.7, 1.3, 0.8)),
        samples=(REFERENCE_S,) * 4,
    )
    assert t.worst == pytest.approx(1.2)
    assert t.median == pytest.approx(0.8)


def test_one_ratio_from_the_median_of_every_sample() -> None:
    # a sample slow from noise (and a whole slow block) does not move the ratio: the median of all
    t = MonthTimes(
        runs=((2.0,), (2.2,), (1.9,)),
        samples=(2 * REFERENCE_S,) * 9
        + (5 * REFERENCE_S,)
        + (2 * REFERENCE_S,) * 9
        + (3 * REFERENCE_S,) * 9,
    )
    assert t.workload == pytest.approx(2 * REFERENCE_S)
    assert t.raw == pytest.approx([2.0])
    assert t.months == pytest.approx([1.0])
    assert "runner x2.00" in t.note() and "of 28 samples" in t.note()


def test_time_months_plays_fresh_copies_and_removes_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    taken: list[int] = []

    def samples(n: int = calibration.SAMPLES) -> list[float]:
        taken.append(len(made))  # how many runs had been played at each calibration
        return [REFERENCE_S] * n

    monkeypatch.setattr(calibration, "samples", samples)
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
    assert taken == [0, 1, 2, 3]  # before the first run and after each
    assert len(t.samples) == 4 * calibration.SAMPLES
