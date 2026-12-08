"""Play one part of a weekly balance shard's runs and save them (M59b; CI's weekly `play` jobs).

    uv run --project backend python tools/weekly_play.py v4 --seeds 1-10 --part 1/2 --out FILE
    uv run --project backend python tools/weekly_play.py v5 --seeds 1-5 --part 2/2 --out FILE

A weekly shard (`make weekly-v4-a`: tests/balance/test_v4_balance.py on seeds 1-10; `make
weekly-m43-a1`: test_v5_balance.py on seeds 1-5) plays every (strategy, seed) run and then judges
them. M59b splits the playing across jobs: part K of N plays every N-th run of the shard's plan
(the order `run_all` plays them in), from the K-th, with a process pool of `os.cpu_count()`
workers, and saves them with the module's own `save`. The shard's test then loads every part
(TST_V4_LOAD / TST_V5_LOAD) and judges the same runs: the engine is deterministic (ADR-0002),
so a run played in another job is the run the test would have played.
"""

from __future__ import annotations

import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"


def seeds(spec: str) -> list[int]:
    lo, _, hi = spec.partition("-")
    return list(range(int(lo), int(hi or lo) + 1))


def part_of(plan: list[tuple[str, int]], k: int, n: int) -> list[tuple[str, int]]:
    if not 1 <= k <= n:
        raise ValueError(f"--part must be K/N with 1 <= K <= N, got {k}/{n}")
    return plan[k - 1 :: n]


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("module", choices=("v4", "v5"))
    p.add_argument("--seeds", required=True)
    p.add_argument("--part", required=True, help="K/N")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--dynasty", action="store_true", help="v5: the family games to 2069")
    p.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    a = p.parse_args(argv)
    out = a.out.resolve()
    os.environ.setdefault("TST_LLM_ADAPTER", "mock")
    os.chdir(BACKEND)
    sys.path.insert(0, str(BACKEND))
    from tst.balance import v4, v5

    k, n = (int(x) for x in a.part.split("/"))
    if a.module == "v4":
        names: tuple[str, ...] = v4.PLAYED
        fn = v4.play
        save = v4.save
    else:
        names = tuple(v5.V5) if a.dynasty else v5.PLAYED
        fn = v5.play_dynasty if a.dynasty else v5.play
        save = v5.save  # type: ignore[assignment]
    plan = [(s, seed) for s in names for seed in seeds(a.seeds)]
    mine = part_of(plan, k, n)
    print(f"{a.module} seeds {a.seeds} part {k}/{n}: {len(mine)} of {len(plan)} runs", flush=True)
    with ProcessPoolExecutor(max(1, a.jobs)) as pool:
        runs = list(pool.map(fn, mine))  # type: ignore[arg-type]
    out.parent.mkdir(parents=True, exist_ok=True)
    save(runs, out)  # type: ignore[arg-type]
    print(f"saved {len(runs)} runs to {out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
