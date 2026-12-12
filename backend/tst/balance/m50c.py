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
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Final

from tst.balance import m30, m50b
from tst.balance.game import Game
from tst.sim.calendar import format_turn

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


# --- Sub-task 4: M28's history fingerprint for 1995-2009 ---------------------------------------

HISTORY_SEEDS: Final = tuple(range(1, 11))
HISTORY_START: Final = 1995
HISTORY_FILE: Final = (
    Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "m50c_history_1995.json"
)


def history_fingerprint(seed: int) -> m50b.Fingerprint:
    """M28's fingerprint (41.8 target 1) of a do-nothing game begun in January 1995, to December
    2009 (M50b's, from 1995)."""
    return m50b.history_fingerprint(seed, m50b.HISTORY_LAST, HISTORY_START)


def history_all(
    seeds: Sequence[int] = HISTORY_SEEDS, workers: int = 4
) -> dict[str, m50b.Fingerprint]:
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return {str(s): f for s, f in zip(seeds, pool.map(history_fingerprint, seeds), strict=True)}


def recorded_history() -> dict[str, m50b.Fingerprint]:
    out: dict[str, m50b.Fingerprint] = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    return out


def write_history(fingerprints: dict[str, m50b.Fingerprint]) -> None:
    text = json.dumps(fingerprints, indent=1, sort_keys=True) + "\n"
    HISTORY_FILE.write_text(text, encoding="utf-8", newline="\n")


# --- Sub-task 5: Cash out before the crash (M51's method) ---------------------------------------

CASH_OUT: Final = "cash_out_before_the_crash"
SCENARIO_SEEDS: Final = tuple(range(1, 11))


def cash_out_sensible(game: Game) -> None:
    """The sensible plan: M50b's bust plan (raise when a round is open, launch, marketing at
    10% of revenue, never hire, cut one person a month to a core when runway is under a year),
    hiring the banks as soon as the company is eligible."""
    from tst.balance.strategies import go_public

    m50b.bust_sensible(game)
    go_public(game)


def cash_out_passive(game: Game) -> None:
    """The passive player: keeps what the scenario gave and does nothing (never lists)."""


CASH_OUT_SCRIPTS: Final[dict[str, Callable[[Game], None]]] = {
    "sensible": cash_out_sensible,
    "passive": cash_out_passive,
}


def cash_out_job(job: tuple[int, str]) -> tuple[int, str, str | None, str]:
    """(seed, script, scenario result, the listing month or "not listed") for one run."""
    from tst.balance import m51
    from tst.sim.state import public_of

    seed, script = job
    game = m51.start_scenario(m30.loaded(), CASH_OUT, seed)
    run = m51.play(game, CASH_OUT_SCRIPTS[script], CASH_OUT, seed, script)
    listed = public_of(game.state, game.state.player.id)
    when = format_turn(listed.listed_turn) if listed is not None else "not listed"
    return seed, script, run.result, f"{when}; {game.state.save_meta.game_state}"


def cash_out_runs(
    seeds: Sequence[int] = SCENARIO_SEEDS, workers: int = 4
) -> list[tuple[int, str, str | None, str]]:
    plan = [(s, sc) for sc in CASH_OUT_SCRIPTS for s in seeds]
    with ProcessPoolExecutor(workers) as pool:
        return list(pool.map(cash_out_job, plan))


if __name__ == "__main__":
    if "--write-identity" in sys.argv:
        identity_write(identity_hashes(workers=4))
    if "--write-history" in sys.argv:
        write_history(history_all())
