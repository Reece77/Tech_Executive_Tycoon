"""M50c (the 1995 start, formulas.md 60.8-60.11): readings and the 2000 guard.

The guard (brief, "Lane"): 2000, 2008 and 2010 games are identical to `main` before M50c. M50b's
fixture already holds a 2008 and a 2010 game; `tests/fixtures/m50c_identity_hashes.json` adds a
2000 game the same way (M30's strategies full_integrator and research_heavy on seeds 1-3, 120
months, every month's full-state digest), recorded on `main` before any M50c change
(`uv run python -m tst.balance.m50c --write-identity`).
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Final

from tst.balance import m30, m50b

IDENTITY_SEEDS: Final = (1, 2, 3)
IDENTITY_STRATEGIES: Final = ("full_integrator", "research_heavy")
IDENTITY_YEARS: Final = (2000,)
IDENTITY_MONTHS: Final = 120  # 2000-2009: the 2000 world's own history, and its 2008 step
IDENTITY_FILE: Final = (
    Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "m50c_identity_hashes.json"
)

type Job = m50b.Job


def identity_jobs() -> list[Job]:
    return [
        (name, seed, year)
        for year in IDENTITY_YEARS
        for name in IDENTITY_STRATEGIES
        for seed in IDENTITY_SEEDS
    ]


def identity_hashes(workers: int = 1, months: int = IDENTITY_MONTHS) -> m30.Hashes:
    todo = identity_jobs()
    if workers <= 1:
        return {m50b.identity_key(j): m50b.identity_run(j, months) for j in todo}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        runs = pool.map(m50b.identity_run, todo, [months] * len(todo))
        return {m50b.identity_key(j): r for j, r in zip(todo, runs, strict=True)}


def identity_recorded() -> m30.Hashes:
    out: m30.Hashes = json.loads(IDENTITY_FILE.read_text(encoding="utf-8"))
    return out


def identity_write(hashes: m30.Hashes) -> None:
    text = json.dumps(hashes, indent=0, sort_keys=True) + "\n"
    IDENTITY_FILE.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    if "--write-identity" in sys.argv:
        identity_write(identity_hashes(workers=4))
