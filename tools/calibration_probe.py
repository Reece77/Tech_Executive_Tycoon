"""M60c TEMPORARY probe (removed before merge): which fixed workload tracks a late month across
runner types. Plays months of a save, each followed by each candidate workload (median of
SAMPLES), and prints JSON: the CPU, each month's wall time and each candidate's time.

    uv run --project backend python tools/calibration_probe.py <save> [--months 6]
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import os
import shutil
import sqlite3
import statistics
import sys
import tempfile
import time
from collections.abc import Callable
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
SAMPLES = 7


def w_current() -> int:
    acc: dict[int, tuple[int, ...]] = {}
    total = Fraction(0)
    digest = hashlib.sha256()
    for i in range(400_000):
        acc[i % 997] = (i, i * 7 % 13, len(acc))
        if i % 50 == 0:
            total += Fraction(i, 97)
        digest.update(i.to_bytes(4, "little"))
    return len(acc) + int(total) + digest.digest()[0]


def w_dict() -> int:
    acc: dict[int, tuple[int, ...]] = {}
    for i in range(400_000):
        acc[i % 997] = (i, i * 7 % 13, len(acc))
    return len(acc)


def w_frac() -> int:
    total = Fraction(0)
    for i in range(0, 400_000, 50):
        total += Fraction(i, 97)
    return int(total)


def w_sha() -> int:
    digest = hashlib.sha256()
    for i in range(400_000):
        digest.update(i.to_bytes(4, "little"))
    return digest.digest()[0]


@dataclasses.dataclass(frozen=True, slots=True)
class _Row:
    id: int
    name: str
    value: int
    share: float
    tags: tuple[str, ...]

    def score(self) -> int:
        return self.value * 3 + len(self.tags)


def w_obj() -> int:
    rows = [_Row(i, f"r{i}", i * 7 % 1013, i / 977, ("a", "b")) for i in range(4_000)]
    out = 0
    for _ in range(6):
        rows = [dataclasses.replace(r, value=r.value + 1) if r.id % 3 else r for r in rows]
        by: dict[str, list[_Row]] = {}
        for r in rows:
            by.setdefault(r.name[-1], []).append(r)
        out += sum(r.score() for r in sorted(rows, key=lambda r: (r.value, r.id))[:100])
        out += len(by)
    return out


def w_sql() -> int:
    con = sqlite3.connect(":memory:")
    con.execute("create table t (id integer primary key, k integer, v text, n integer)")
    con.execute("create index ik on t(k)")
    con.executemany(
        "insert into t values (?, ?, ?, ?)", ((i, i % 97, f"v{i}", i * 3) for i in range(20_000))
    )
    con.executemany("update t set n = n + 1 where id = ?", ((i,) for i in range(0, 20_000, 2)))
    total = 0
    for k in range(97):
        total += sum(r[0] for r in con.execute("select n from t where k = ?", (k,)))
    con.close()
    return total


def w_mem() -> int:
    # a large heap walked in a scattered order: cache and TLB misses, as a month's state does
    n = 150_000
    items = [(i, i * 3, str(i)) for i in range(n)]
    order, x = [], 1
    for _ in range(n):
        x = (x * 1103515245 + 12345) % 2_147_483_648
        order.append(x % n)
    total = 0
    for _ in range(2):
        for j in order:
            total += items[j][1]
    return total


def w_alloc() -> int:
    # short-lived dicts, lists and objects: the allocator and the cyclic collector
    out = 0
    for i in range(60_000):
        d = {"a": i, "b": [i, i + 1], "c": _Row(i, "x", i, 0.5, ())}
        out += len(d["b"]) + d["c"].value
    return out


CANDIDATES: dict[str, Callable[[], int]] = {
    "current": w_current,
    "dict": w_dict,
    "frac": w_frac,
    "sha": w_sha,
    "obj": w_obj,
    "sql": w_sql,
    "mem": w_mem,
    "alloc": w_alloc,
}


def sample(fn: Callable[[], int]) -> float:
    times = []
    for _ in range(SAMPLES):
        start = time.perf_counter()
        fn()
        times.append(time.perf_counter() - start)
    return statistics.median(times)


def cpu() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return "?"


def main() -> None:
    os.environ.setdefault("TST_LLM_ADAPTER", "mock")
    parser = argparse.ArgumentParser()
    parser.add_argument("save", type=Path)
    parser.add_argument("--months", type=int, default=6)
    args = parser.parse_args()
    from tests.conftest import DATA_DIR
    from tests.helpers import answer_critical
    from tst.db import migrate
    from tst.db.repository import run_turn
    from tst.loader import load_all

    loaded = load_all(DATA_DIR)
    folder = Path(tempfile.mkdtemp())
    path = folder / args.save.name
    shutil.copy(args.save, path)
    migrate.ensure_current(path)
    answer_critical(path, loaded)
    run_turn(path, loaded)  # warm-up
    out: dict[str, object] = {"cpu": cpu(), "months": [], **{k: [] for k in CANDIDATES}}
    for _ in range(args.months):
        answer_critical(path, loaded)
        start = time.perf_counter()
        run_turn(path, loaded)
        out["months"].append(time.perf_counter() - start)  # type: ignore[attr-defined]
        for k, fn in CANDIDATES.items():
            out[k].append(sample(fn))  # type: ignore[attr-defined]
    print("PROBE " + json.dumps(out))
    shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
    main()
