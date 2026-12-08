"""A runner's speed beside a wall-time guard (M35a, M36p's follow-up): a fixed CPU-bound
workload in pure Python, timed the same way as the month it sits next to, so a slow runner
shows in the log. The guards stay in milliseconds; M30's 500 ms guard on the V6 saves reads the
median divided by the runner's ratio (product manager, 2026-11-17)."""

from __future__ import annotations

import hashlib
import shutil
import statistics
import time
from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

# Reece's rule (PM ruling 2026-11-28, M60): every month, from 2010 to 2100, takes under 1,000 ms
# runner-adjusted (its wall time over the runner's ratio, measured alone). It replaces the
# 400 / 500 / 550 ms medians of M30, M45, M37 and M52.
MONTH_S = 1.0


def adjusted(seconds: float, workload_s: float) -> float:
    """`seconds` on the reference container: divided by the runner's ratio."""
    return seconds / (workload_s / REFERENCE_S)


# The workload's median on the M35a container (4 CPUs, Linux, Python 3.12), in seconds: a
# runner's ratio to it says how much faster or slower that runner is.
REFERENCE_S = 0.070
REPEATS = 5


def _workload() -> int:
    """Dict, tuple, Fraction and hashing work in the proportions a month does."""
    acc: dict[int, tuple[int, ...]] = {}
    total = Fraction(0)
    digest = hashlib.sha256()
    for i in range(400_000):
        acc[i % 997] = (i, i * 7 % 13, len(acc))
        if i % 50 == 0:
            total += Fraction(i, 97)
        digest.update(i.to_bytes(4, "little"))
    return len(acc) + int(total) + digest.digest()[0]


def calibrate() -> float:
    """The workload's median wall time in seconds."""
    times = []
    for _ in range(REPEATS):
        start = time.perf_counter()
        _workload()
        times.append(time.perf_counter() - start)
    return statistics.median(times)


def runner_note(month_s: float, workload_s: float | None = None) -> str:
    """'runner x1.20 (workload 120 ms against 100 ms); month = 3.1 workloads'. Pass the
    workload's time from `calibrate()` to reuse it rather than time it again."""
    w = calibrate() if workload_s is None else workload_s
    return (
        f"runner x{w / REFERENCE_S:.2f} (workload {w * 1000:.0f} ms against "
        f"{REFERENCE_S * 1000:.0f} ms); month = {month_s / w:.1f} workloads"
    )


# M59b: a month guard plays its months RUNS times, each from a fresh copy of the same save (so the
# same months; the engine is deterministic), each run calibrated beside it. Each month's reading is
# the median of its RUNS adjusted times, and the guard reads the median and the worst of those:
# a month slow on one run only (runner noise) no longer decides, and a month slow on every run
# still does.
RUNS = 3


@dataclass(frozen=True, slots=True)
class MonthTimes:
    runs: tuple[tuple[float, ...], ...]  # each run's months, seconds of wall time
    workloads: tuple[float, ...]  # calibrate() beside each run

    @property
    def months(self) -> list[float]:
        """Each month's median over the runs, adjusted (seconds on the reference container)."""
        per_run = [
            [adjusted(m, w) for m in run] for run, w in zip(self.runs, self.workloads, strict=True)
        ]
        return [statistics.median(ms) for ms in zip(*per_run, strict=True)]

    @property
    def median(self) -> float:
        return statistics.median(self.months)

    @property
    def worst(self) -> float:
        return max(self.months)

    @property
    def raw(self) -> list[float]:
        """Each month's median wall time over the runs (seconds, unadjusted)."""
        return [statistics.median(ms) for ms in zip(*self.runs, strict=True)]

    def note(self) -> str:
        """'runs [...] ms; runner x1.10, x1.12, x1.09 (workload ...); adjusted months [...]'"""
        runs = "; ".join(str([round(m * 1000) for m in run]) for run in self.runs)
        ratios = ", ".join(f"x{w / REFERENCE_S:.2f}" for w in self.workloads)
        return (
            f"{len(self.runs)} runs ({runs}) ms; runner {ratios} (workload median "
            f"{statistics.median(self.workloads) * 1000:.0f} ms against {REFERENCE_S * 1000:.0f} "
            f"ms); each month's median adjusted {[round(m * 1000) for m in self.months]} ms"
        )


def time_months(
    copy: Callable[[], Path], play: Callable[[Path], list[float]], runs: int = RUNS
) -> MonthTimes:
    """`copy` makes a fresh copy of the save in a folder of its own and `play` returns its timed
    months' seconds; `runs` times, each followed by calibrate(), each copy's folder removed after
    its run."""
    times, workloads = [], []
    for _ in range(runs):
        path = copy()
        try:
            times.append(tuple(play(path)))
        finally:
            shutil.rmtree(path.parent, ignore_errors=True)
        workloads.append(calibrate())
    assert len({len(t) for t in times}) == 1, "every run times the same months"
    return MonthTimes(tuple(times), tuple(workloads))
