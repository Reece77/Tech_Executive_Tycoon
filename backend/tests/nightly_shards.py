"""The nightly's split (M59b): which shard and which part runs each `nightly` test.

Most nightly tests start a process pool of `os.cpu_count()` workers (TST_BALANCE_JOBS); under
`-n auto` four of them shared CI's four cores, sixteen processes on four cores, and a test took
three to four times as long as it does alone (`test_balance_targets` 100-127 minutes in a shard,
`make balance` the same runs alone in 28-55). So each nightly shard runs in two parts
(`tools/nightly_shard.py`):

- **pooled**: the tests that use more than one core (their measured CPU seconds over wall seconds
  at least POOLED_CPU_RATIO), one at a time (`-n 0`), each with the whole runner;
- **serial**: the single-core tests, `-n auto --dist loadfile`, so a file's tests share a worker
  and its module caches as before.

`backend/tests/nightly_times.json` holds each test's seconds and CPU seconds measured that way on
CI (the nightly's `durations` artifact; docs/ci.md). Tests sharing a module-scoped fixture, or a
module-level cache no fixture shows (TOGETHER), form a group that stays on one shard, so a cache is
built once as it was when they were measured. Groups go heaviest first to the shard whose
predicted time grows least: pooled seconds add up; the serial part takes its seconds over
WORKERS, or its heaviest file if that is longer.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

TIMES_FILE = Path(__file__).resolve().parent / "nightly_times.json"

POOLED_CPU_RATIO = 1.5  # CPU seconds / wall seconds from which a test counts as pooled
WORKERS = 4  # CI's runner: 4 vCPUs (public repository), so `-n auto` starts four workers
# Module-level caches no fixture shows: the tests whose node ids start with one of these share
# them (test_m37_balance's _RUNS and _REFERENCE: target 1's four tests replay the same runs).
TOGETHER = ("tests/balance/test_m37_balance.py::test_52_5_target_1_",)


@dataclass(frozen=True, slots=True)
class Times:
    seconds: float
    cpu: float

    @property
    def pooled(self) -> bool:
        return self.cpu >= POOLED_CPU_RATIO * self.seconds


def load_times(path: Path = TIMES_FILE) -> dict[str, Times]:
    if not path.exists():
        return {}
    raw = json.loads(path.read_text())
    return {k: Times(float(v["s"]), float(v["cpu"])) for k, v in raw.items()}


def file_of(nodeid: str) -> str:
    return nodeid.split("::", 1)[0]


def groups(links: Mapping[str, Iterable[str]]) -> dict[str, str]:
    """Each test's group: tests linked by a shared key (a module-scoped fixture's name, scoped to
    the test's file, or a TOGETHER prefix) are one group, named by its first node id."""
    parent: dict[str, str] = {n: n for n in links}

    def find(n: str) -> str:
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n

    first: dict[str, str] = {}
    for n in sorted(links):
        keys = [f"{file_of(n)}::<{k}>" for k in links[n]]
        keys += [p for p in TOGETHER if n.startswith(p)]
        for key in keys:
            if key in first:
                a, b = find(first[key]), find(n)
                if a != b:
                    parent[max(a, b)] = min(a, b)
            else:
                first[key] = n
    return {n: find(n) for n in links}


@dataclass(frozen=True, slots=True)
class Plan:
    shard: dict[str, int]  # node id -> shard (0-based)
    pooled: dict[str, bool]  # node id -> runs in the pooled part
    seconds: list[float]  # each shard's predicted seconds (both parts)


def _predict(pooled_s: float, serial_files: Mapping[str, float]) -> float:
    serial = sum(serial_files.values())
    return pooled_s + max(serial / WORKERS, max(serial_files.values(), default=0.0))


def _after(unit: tuple[bool, str], s: float, pooled_s: float, serial: Mapping[str, float]) -> float:
    """A shard's predicted seconds with `unit` (pooled?, name) of `s` seconds added."""
    if unit[0]:
        return _predict(pooled_s + s, serial)
    files = dict(serial)
    files[unit[1]] = files.get(unit[1], 0.0) + s
    return _predict(pooled_s, files)


def plan(group_of: Mapping[str, str], times: Mapping[str, Times], shards: int) -> Plan:
    """The split of the tests in `group_of` (node id -> group) into `shards` shards. A test
    missing from `times` counts as pooled, at the mean seconds of the measured ones."""
    known = [t.seconds for n, t in times.items() if n in group_of]
    default = Times(sum(known) / len(known) if known else 60.0, float("inf"))
    t = {n: times.get(n, default) for n in group_of}
    members: dict[str, list[str]] = {}
    for n in sorted(group_of):
        members.setdefault(group_of[n], []).append(n)
    pooled = {g: any(t[n].pooled for n in ns) for g, ns in members.items()}
    # the serial part's unit is the file (--dist loadfile); the pooled part's, the group
    units: dict[tuple[bool, str], list[str]] = {}
    for g, ns in members.items():
        key = (True, g) if pooled[g] else (False, file_of(g))
        units.setdefault(key, []).extend(ns)
    weight = {u: sum(t[n].seconds for n in ns) for u, ns in units.items()}

    def load(u: tuple[bool, str]) -> float:
        return weight[u] if u[0] else weight[u] / WORKERS

    pooled_s = [0.0] * shards
    serial: list[dict[str, float]] = [{} for _ in range(shards)]
    shard: dict[str, int] = {}
    for u in sorted(units, key=lambda u: (-load(u), u)):
        k = min(range(shards), key=lambda i: (_after(u, weight[u], pooled_s[i], serial[i]), i))
        if u[0]:
            pooled_s[k] += weight[u]
        else:
            serial[k][u[1]] = serial[k].get(u[1], 0.0) + weight[u]
        for n in units[u]:
            shard[n] = k
    return Plan(
        shard=shard,
        pooled={n: pooled[group_of[n]] for n in group_of},
        seconds=[_predict(pooled_s[k], serial[k]) for k in range(shards)],
    )
