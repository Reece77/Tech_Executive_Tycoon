"""M68's readings of v7's design weaknesses (docs/tasks/M68-v8-balance-pass-one.md, sub-task 3)
against docs/formulas.md 68.9, for the sensible player (`tst.balance.sensible`) as every
founder-played strategy runs it, on hand-picked nothing: each strategy's own company from
January 2010.

- **Mentoring works (68.9 target 3, as the sensible player pairs):** at month MENTOR_AT the game
  forks. In one arm the sensible player's own mentor pairs stand; in the other every pair is
  ended. Neither arm makes a new pair for MENTOR_MONTHS (same draws otherwise). The target:
  the paired mentees' current ability gained in that year, summed over the strategy's seeds, at
  least T3_GAIN x the same people's gain unpaired.
- **Talks are fair (68.9 target 5, for every strategy):** every contract talk the sensible step
  closes by Skip in MONTHS months (renewals, raise answers, counters), agreed salary against the
  person's market value V when the talk opened: the median |agreed / V - 1| at most T5_WITHIN,
  for each strategy (M63's target 5 reads M47's script on renewals only).

True values are read here (current ability); this is a tool.
"""

from __future__ import annotations

import copy
import os
import statistics
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from typing import Final

from tst.balance import sensible as v7
from tst.balance.game import PLAYER, Game, start_game
from tst.balance.m30 import loaded
from tst.balance.report import SCENARIO
from tst.balance.strategies_v2 import STRATEGIES

SEEDS: Final = tuple(range(1, 11))
MONTHS: Final = 120  # the talks' window: V1's ten years (as built; not the brief's 61)
MENTOR_AT: Final = 48  # the fork: four years in, when every strategy has seniors
MENTOR_MONTHS: Final = 12
T3_GAIN: Final = 1.20  # 68.9 target 3
T5_WITHIN: Final = 0.10  # 68.9 target 5
# M71r-B (review 12 R12-25): T5 read "met" with no talks at all, so a sensible step whose talks
# stopped closing kept the nightly green. Each strategy that hires must close at least this many
# talks of each occasion over its seeds (main, seeds 1-10: 8 raises for bootstrap-frugal, the
# fewest; every other count 26 or more). do-nothing hires nobody and closes none.
T5_MIN_TALKS: Final = 5
OCCASIONS: Final = ("renewal", "raise", "counter")
NO_TALKS: Final = frozenset({"do-nothing"})


@dataclass(frozen=True, slots=True)
class Run:
    strategy: str
    seed: int
    pairs: int  # pairs standing at the fork
    paired_gain: float  # summed CA gain of those mentees, paired
    unpaired_gain: float  # ... the same people, every pair ended
    talks: tuple[tuple[str, float], ...]  # (occasion, agreed / V) per closed talk


def _fork(game: Game) -> Game:
    out = copy.copy(game)
    out.balances = dict(game.balances)
    out.snapshots = list(game.snapshots)
    out.month_lines = list(game.month_lines)
    out.group_lines = list(game.group_lines)
    out.refused = copy.copy(game.refused)
    out.notes = dict(game.notes)
    out.pnl = dict(game.pnl)
    out.group_pnl = dict(game.group_pnl)
    out.founder_value = dict(game.founder_value)
    out.traction_above_floor = dict(game.traction_above_floor)
    out.talks = list(game.talks)
    return out


def _ca(game: Game, pid: int) -> float | None:
    from tst.sim.people.models import current_ability

    e = game.state.employment_of(pid)
    if e is None or e.company_id != PLAYER:
        return None
    return current_ability(game.state.person(pid), game.loaded.game_data)


def _mentoring(game: Game, strategy: str) -> tuple[int, float, float]:
    mentees = [p.mentee_id for p in game.state.careers.mentors if p.company_id == PLAYER]
    if not mentees:
        return 0, 0.0, 0.0
    start = {m: _ca(game, m) for m in mentees}
    paired, unpaired = _fork(game), _fork(game)
    mine = tuple(p for p in game.state.careers.mentors if p.company_id != PLAYER)
    unpaired.state = game.state.evolve(careers=replace(game.state.careers, mentors=mine))
    for arm in (paired, unpaired):
        arm.notes[v7.NO_MENTORING] = 1
        for _ in range(MENTOR_MONTHS):
            if arm.state.ended:
                break
            STRATEGIES[strategy](arm)
            arm.turn()
    a = b = 0.0
    n = 0
    for m in mentees:
        s, x, y = start[m], _ca(paired, m), _ca(unpaired, m)
        if s is None or x is None or y is None:
            continue
        a, b, n = a + x - s, b + y - s, n + 1
    return n, a, b


def run_one(job: tuple[str, int]) -> Run:
    strategy, seed = job
    game = start_game(loaded(), seed, SCENARIO)
    script = STRATEGIES[strategy]
    mentoring = (0, 0.0, 0.0)
    for _ in range(MONTHS):
        if game.state.turn == MENTOR_AT:
            mentoring = _mentoring(game, strategy)
        script(game)
        game.turn()
        if game.state.ended:
            break
    talks = tuple((occ, agreed / v) for _, occ, agreed, v in game.talks if v > 0)
    return Run(strategy, seed, *mentoring, talks)


def run(
    strategies: Sequence[str] = tuple(STRATEGIES),
    seeds: Sequence[int] = SEEDS,
    jobs: int = os.cpu_count() or 1,
) -> tuple[Run, ...]:
    work = [(s, n) for s in strategies for n in seeds]
    with ProcessPoolExecutor(max_workers=min(jobs, len(work))) as pool:
        return tuple(pool.map(run_one, work))


def t3(runs: Sequence[Run]) -> tuple[float | None, int]:
    """Paired / unpaired gain summed over runs, and the pairs counted."""
    a = sum(r.paired_gain for r in runs)
    b = sum(r.unpaired_gain for r in runs)
    n = sum(r.pairs for r in runs)
    return (a / b if b > 0 else None), n


def t5(runs: Sequence[Run], occasion: str | None = None) -> tuple[float | None, float | None, int]:
    """(median |agreed / V - 1|, median agreed / V, talks)."""
    ratios = [x for r in runs for occ, x in r.talks if occasion is None or occ == occasion]
    if not ratios:
        return None, None, 0
    return (
        statistics.median(abs(x - 1) for x in ratios),
        statistics.median(ratios),
        len(ratios),
    )


def met(runs: Sequence[Run]) -> bool:
    """T3 over every pair the sensible step made; T5 for each strategy that hires, which must
    close at least T5_MIN_TALKS talks of each occasion."""
    gain, _ = t3(runs)
    if gain is None or gain < T3_GAIN:
        return False
    for s in dict.fromkeys(r.strategy for r in runs):
        mine = [r for r in runs if r.strategy == s]
        if s in NO_TALKS:
            continue
        if any(t5(mine, occ)[2] < T5_MIN_TALKS for occ in OCCASIONS):
            return False
        gap, _, _n = t5(mine)
        if gap is None or gap > T5_WITHIN:
            return False
    return True


def report(runs: Sequence[Run]) -> str:
    fmt = lambda v: "n/a" if v is None else f"{v:.3f}"  # noqa: E731
    lines = [f"M68 sensible-player readings (68.9 T3 and T5), {MONTHS} months"]
    strategies = list(dict.fromkeys(r.strategy for r in runs))
    g, n = t3(runs)
    lines.append(f"T3 all strategies: paired/unpaired x{fmt(g)} over {n} pairs (>= {T3_GAIN})")
    for s in strategies:
        mine = [r for r in runs if r.strategy == s]
        g, n = t3(mine)
        gap, med, k = t5(mine)
        parts = []
        for occ in OCCASIONS:
            _gap, om, ok = t5(mine, occ)
            parts.append(f"{occ} {fmt(om)}x/{ok}")
        lines.append(
            f"{s}: T3 x{fmt(g)} ({n} pairs); T5 median |gap| {fmt(gap)} (median {fmt(med)}x, "
            f"{k} talks; {', '.join(parts)})"
        )
    lines.append("met" if met(runs) else "MISSED")
    return "\n".join(lines)


if __name__ == "__main__":
    import sys

    names = sys.argv[1].split(",") if len(sys.argv) > 1 else tuple(STRATEGIES)
    seeds = tuple(int(x) for x in sys.argv[2].split(",")) if len(sys.argv) > 2 else SEEDS
    print(report(run(names, seeds)))
