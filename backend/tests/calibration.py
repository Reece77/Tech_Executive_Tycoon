"""A runner's speed beside a wall-time guard (M35a, M36p's follow-up): a fixed CPU-bound
workload (M60c: object work and in-memory SQLite), timed the same way as the month it sits next
to, so a slow runner shows in the log. The guards stay in milliseconds; M30's 500 ms guard on
the V6 saves reads the median divided by the runner's ratio (product manager, 2026-11-17)."""

from __future__ import annotations

import shutil
import sqlite3
import statistics
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

# Reece's rule (PM ruling 2026-11-28, M60): every month, from 2010 to 2100, takes under 1,000 ms
# runner-adjusted (its wall time over the runner's ratio, measured alone). It replaces the
# 400 / 500 / 550 ms medians of M30, M45, M37 and M52.
MONTH_S = 1.0


def adjusted(seconds: float, workload_s: float) -> float:
    """`seconds` on the reference container: divided by the runner's ratio."""
    return seconds / (workload_s / REFERENCE_S)


# M60c: the workload's median, in seconds, on the reference: chosen so that over the 24 CI runners
# M60c's probe measured (six CPU types), a month's adjusted time reads the same on average (the
# geometric mean) as against M35a's workload and its 70 ms. The budget is unchanged on average;
# only the runner's bias goes (CHANGELOG, M60c).
REFERENCE_S = 0.089


@dataclass(frozen=True, slots=True)
class _Row:
    id: int
    name: str
    value: int
    share: float
    tags: tuple[str, ...]

    def score(self) -> int:
        return self.value * 3 + len(self.tags)


def _objects() -> int:
    """Frozen slotted dataclasses replaced, grouped and sorted, as the engine's state is."""
    rows = [_Row(i, f"r{i}", i * 7 % 1013, i / 977, ("a", "b")) for i in range(4_000)]
    out = 0
    for _ in range(6):
        rows = [replace(r, value=r.value + 1) if r.id % 3 else r for r in rows]
        by: dict[str, list[_Row]] = {}
        for r in rows:
            by.setdefault(r.name[-1], []).append(r)
        out += sum(r.score() for r in sorted(rows, key=lambda r: (r.value, r.id))[:100])
        out += len(by)
    return out


def _sql() -> int:
    """SQLite inserts, updates and indexed reads in memory, as a month's write and reads are."""
    con = sqlite3.connect(":memory:")
    try:
        con.execute("create table t (id integer primary key, k integer, v text, n integer)")
        con.execute("create index ik on t(k)")
        con.executemany(
            "insert into t values (?, ?, ?, ?)",
            ((i, i % 97, f"v{i}", i * 3) for i in range(20_000)),
        )
        con.executemany("update t set n = n + 1 where id = ?", ((i,) for i in range(0, 20_000, 2)))
        total = 0
        for k in range(97):
            total += sum(r[0] for r in con.execute("select n from t where k = ?", (k,)))
        return total
    finally:
        con.close()


def _workload() -> int:
    """M60c: object work twice and SQLite once, the mix that tracked a 2069 month best across
    runner types (M60c's probe: the month over this workload varied 2.4% between 24 runners of six
    CPU types, against 4.8% for M35a's dict, Fraction and hashing loop, which read fast CPUs'
    months up to 9% slow and old ones' 9% fast)."""
    return _objects() + _objects() + _sql()


# M60c: a calibration is SAMPLES timings of the workload and reads their median; a guard
# calibrates before its first run and after each run, and reads the median of all those samples
# (its machine's one ratio), so a sample or a block slow from noise no longer moves the ratio.
SAMPLES = 9


def samples(n: int = SAMPLES) -> list[float]:
    """`n` timings of the workload, seconds each."""
    times = []
    for _ in range(n):
        start = time.perf_counter()
        _workload()
        times.append(time.perf_counter() - start)
    return times


def calibrate(n: int = SAMPLES) -> float:
    """The workload's median wall time in seconds over `n` samples."""
    return statistics.median(samples(n))


def runner_note(month_s: float, workload_s: float | None = None) -> str:
    """'runner x1.20 (workload 120 ms against 100 ms); month = 3.1 workloads'. Pass the
    workload's time from `calibrate()` to reuse it rather than time it again."""
    w = calibrate() if workload_s is None else workload_s
    return (
        f"runner x{w / REFERENCE_S:.2f} (workload {w * 1000:.0f} ms against "
        f"{REFERENCE_S * 1000:.0f} ms); month = {month_s / w:.1f} workloads"
    )


# M59b: a month guard plays its months RUNS times, each from a fresh copy of the same save (so the
# same months; the engine is deterministic). Each month's reading is the median of its RUNS wall
# times, adjusted, and the guard reads the median and the worst of those: a month slow on one run
# only (runner noise) no longer decides, and a month slow on every run still does.
# M60c: one ratio for the guard, the median of every calibration sample taken around its runs
# (before the first and after each), instead of each run's own five: a run's ratio read from five
# samples moved up to 9% on one machine.
RUNS = 3


@dataclass(frozen=True, slots=True)
class MonthTimes:
    runs: tuple[tuple[float, ...], ...]  # each run's months, seconds of wall time
    samples: tuple[float, ...]  # every calibration sample around the runs, seconds each

    @property
    def workload(self) -> float:
        """The runner's workload time: the median of all the samples."""
        return statistics.median(self.samples)

    @property
    def ratio(self) -> float:
        return self.workload / REFERENCE_S

    @property
    def raw(self) -> list[float]:
        """Each month's median wall time over the runs (seconds, unadjusted)."""
        return [statistics.median(ms) for ms in zip(*self.runs, strict=True)]

    @property
    def months(self) -> list[float]:
        """Each month's median over the runs, adjusted (seconds on the reference container)."""
        return [adjusted(m, self.workload) for m in self.raw]

    @property
    def median(self) -> float:
        return statistics.median(self.months)

    @property
    def worst(self) -> float:
        return max(self.months)

    def note(self) -> str:
        """'3 runs ([...]) ms; runner x1.10 (workload median 77 ms of 36 samples, 74-81 ms
        between quartiles, against 70 ms); each month's median adjusted [...] ms'"""
        runs = "; ".join(str([round(m * 1000) for m in run]) for run in self.runs)
        q = (
            statistics.quantiles(self.samples, n=4)
            if len(self.samples) > 1
            else [self.workload] * 3
        )
        return (
            f"{len(self.runs)} runs ({runs}) ms; runner x{self.ratio:.2f} (workload median "
            f"{self.workload * 1000:.0f} ms of {len(self.samples)} samples, {q[0] * 1000:.0f}-"
            f"{q[2] * 1000:.0f} ms between quartiles, against {REFERENCE_S * 1000:.0f} ms); each "
            f"month's median adjusted {[round(m * 1000) for m in self.months]} ms"
        )


def time_months(
    copy: Callable[[], Path], play: Callable[[Path], list[float]], runs: int = RUNS
) -> MonthTimes:
    """`copy` makes a fresh copy of the save in a folder of its own and `play` returns its timed
    months' seconds; `runs` times, with SAMPLES calibration samples before the first run and after
    each, each copy's folder removed after its run."""
    times, taken = [], samples()
    for _ in range(runs):
        path = copy()
        try:
            times.append(tuple(play(path)))
        finally:
            shutil.rmtree(path.parent, ignore_errors=True)
        taken += samples()
    assert len({len(t) for t in times}) == 1, "every run times the same months"
    return MonthTimes(tuple(times), tuple(taken))
