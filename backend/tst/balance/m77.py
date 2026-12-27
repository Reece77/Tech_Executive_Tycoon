"""docs/formulas.md 71.7's targets (M77), printed with their values. Target 5 (no strategy
breaks) is the v2-v8 balance suites, run on this branch by the nightly workflow.

One run per seed: the steady script's company from January 2010 for MONTHS months, with the
sensible step (it answers the board's requests, `sensible.board_requests`), launching in a new
region in the years the board expects one.

- T1 no unexplained no: every month, each decision and each question is put to the board as it
  stands, on a copy that plays no further; every no names what the board expects and what it
  sees, or that the year is met and its confidence recovering, and the confidence it needed.
  The same is asked with the confidence playtest 8's board had (46).
- T2 meeting the year keeps the IPO open: each December from the second year in which every
  expectation of the year is met or close, the average confidence is above the IPO's line. A
  seed passes when it holds in all of its such Decembers.
- T3 a release clause holds people: at month KEY_AT the company's best-paid key person is
  approached by the richest rival at POACH_OFFER of their pay, with and without a release fee
  of RELEASE of it (the same draws): on how many seeds they leave. Ten seeds are few, so every
  key person approached at months POACH_AT, pooled over the seeds, must leave at most half as
  often too.
- T4 chemistry shows: at month CHEMISTRY_AT, the median over seeds of each seed's median team of
  two or more has a shown effect other than 0.0%.
"""

from __future__ import annotations

import os
import statistics
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from typing import Final

from tst.balance.game import PLAYER, Game, start_game
from tst.balance.m30 import loaded
from tst.balance.report import SCENARIO
from tst.balance.strategies_v2 import STRATEGIES
from tst.sim.rng import RngFactory
from tst.sim.state import GameState, listed_id, with_seat

SEEDS: tuple[int, ...] = tuple(range(1, 11))
MONTHS: Final = 72
STRATEGY: Final = "steady"
YEAR: Final = 12
PLAYTEST: Final = 46.0  # playtest 8's confidence when its IPO was refused
T2_FROM: Final = 23  # the second December
T2_SEEDS: Final = 0.8  # share of the seeds
KEY_AT: Final = 42  # when the seed's one key person is approached
POACH_AT: Final = (30, 42, 54, 66)  # when every key person is, for the pooled reading
POACH_OFFER: Final = 1.5  # x their pay: an offer worth taking
RELEASE: Final = 1.5  # x their pay
T3_SHARE: Final = 0.5
CHEMISTRY_AT: Final = 36
DECISIONS: Final = ("ipo", "deal", "raise")


@dataclass(frozen=True, slots=True)
class Run:
    seed: int
    refusals: int
    unexplained: int
    example: str  # a refusal at playtest 8's confidence
    decembers: tuple[tuple[int, float], ...]  # (turn, confidence) of the good years
    line: float
    approached: int
    key_left: tuple[bool, bool]  # the seed's one key person: without a release fee, and with
    left_plain: int
    left_release: int
    chemistry: tuple[float, ...]  # each team's shown effect, %


def _pursue(game: Game) -> None:
    """The year's region, launched while it is still to do: a player who reads the Board screen
    plans the year around it. (A second product is beyond the steady script.)"""
    from tst.balance.strategies_v2 import launch_region

    y = game.state.board_room.latest(listed_id(game.state))
    if y is not None and y.milestone == "region" and y.milestone_turn is None:
        launch_region(game)


# --- T1 ---------------------------------------------------------------------------------------


def _explains(reason: str) -> bool:
    said = "it expects " in reason and "it sees " in reason and "change its mind" in reason
    met = "every expectation of the year is met" in reason
    return (said or met or "set out this year" in reason) and any(c.isdigit() for c in reason)


def _with_confidence(state: GameState, company: int, value: float) -> GameState:
    for s in state.board(company):
        if s.confidence is not None:
            state = with_seat(state, replace(s, confidence=value))
    return state


def _refusals(state: GameState) -> list[str]:
    from tst.sim.finance.board import average_confidence
    from tst.sim.finance.board_config import ASK_KINDS
    from tst.sim.finance.board_requests import AskBoard, _ask, ask_problem
    from tst.sim.finance.board_year import vote

    b = loaded().balance
    company = listed_id(state)
    if average_confidence(state, company) is None:
        return []
    out = [r for d in DECISIONS if (r := vote(state, company, d, b)) is not None]
    founder = state.founder_of(PLAYER)
    for ask in ASK_KINDS:
        if founder is not None and ask_problem(state, company, ask, b) is None:
            _, answer = _ask(state, AskBoard(founder.id, ask), company, b)
            if not answer.granted:
                out.append(answer.reason)
    return out


# --- T3 ---------------------------------------------------------------------------------------


def _poached(game: Game, clause: bool) -> tuple[int, int, bool]:
    """(key people approached, how many took the offer, whether the best-paid did), the month
    after an approach to each."""
    from tst.sim.ledger import CASH, account_balance
    from tst.sim.people.careers import ContractClauses
    from tst.sim.people.clauses import put_clauses
    from tst.sim.people.promises import is_key
    from tst.sim.rivals.models import PoachApproach
    from tst.sim.rivals.poaching import answer_approaches
    from tst.sim.state import with_approach

    state, b, d = game.state, game.loaded.balance, game.loaded.game_data

    def cash(company_id: int) -> int:
        return account_balance(game.balances, company_id, CASH)

    rivals = [c.id for c in state.companies if not c.is_player]
    rival = max(rivals, key=lambda c: (cash(c), -c))
    keys = [
        e
        for e in state.staff(PLAYER)
        if e.status == "active"
        and e.person_id != game.founder_id
        and is_key(state, e.person_id, b, d)
    ]
    keys.sort(key=lambda e: (-e.salary_cents, e.person_id))
    state = state.evolve(approaches=())
    for n, e in enumerate(keys, start=1):
        offer = round(e.salary_cents * POACH_OFFER)
        state = with_approach(state, PoachApproach(n, rival, e.person_id, offer, state.turn - 1))
        if clause:
            fee = round(e.salary_cents * RELEASE)
            terms = ContractClauses(
                e.person_id, PLAYER, state.turn, state.turn + 2 * YEAR, release_cents=fee
            )
            state = put_clauses(state, terms, e.person_id)
        else:
            state = put_clauses(state, None, e.person_id)
    after, _ = answer_approaches(state, RngFactory(state.save_meta.master_seed), b, d, cash)
    left = {a.person_id for a in after.approaches if a.status == "accepted"}
    return len(keys), len(left), bool(keys) and keys[0].person_id in left


# --- The run ----------------------------------------------------------------------------------


def run_seed(seed: int) -> Run:
    from tst.api.careers_views import chemistry_out
    from tst.sim.finance.board import average_confidence
    from tst.sim.finance.board_year import expectations

    data = loaded()
    game = start_game(data, seed, SCENARIO)
    refusals = unexplained = approached = 0
    left = [0, 0]
    key = (False, False)
    example = ""
    decembers: list[tuple[int, float]] = []
    chemistry: tuple[float, ...] = ()
    for _ in range(MONTHS):
        STRATEGIES[STRATEGY](game)
        _pursue(game)
        game.turn()
        state = game.state
        if state.ended:
            break
        company = listed_id(state)
        played = state.turn - 1
        at_playtest = _refusals(_with_confidence(state, company, PLAYTEST))
        for reason in (*_refusals(state), *at_playtest):
            refusals += 1
            unexplained += not _explains(reason)
        example = next((r for r in at_playtest if "an IPO" in r), example)
        year = state.board_room.latest(company)
        avg = average_confidence(state, company)
        if played % YEAR == YEAR - 1 and played >= T2_FROM and year is not None and avg is not None:
            now = expectations(year, played, data.balance)
            if all(e.status in ("met", "close") for e in now):
                decembers.append((played, avg))
        if played in POACH_AT:
            n, *plain = _poached(game, clause=False)
            _, *held = _poached(game, clause=True)
            approached += n
            left[0] += plain[0]
            left[1] += held[0]
            if played == KEY_AT:
                key = (bool(plain[1]), bool(held[1]))
        if played == CHEMISTRY_AT:
            chemistry = tuple(u.effect_pct for u in chemistry_out(state, data) if u.members > 1)
    line = data.balance.ipo.board_min_confidence
    return Run(
        seed,
        refusals,
        unexplained,
        example,
        tuple(decembers),
        line,
        approached,
        key,
        left[0],
        left[1],
        chemistry,
    )


@dataclass(frozen=True, slots=True)
class Results:
    runs: tuple[Run, ...]


def run(seeds: Sequence[int] = SEEDS, jobs: int = os.cpu_count() or 1) -> Results:
    if jobs <= 1:
        return Results(tuple(run_seed(s) for s in seeds))
    with ProcessPoolExecutor(max_workers=min(jobs, len(seeds))) as pool:
        return Results(tuple(pool.map(run_seed, seeds)))


def t1(r: Results) -> tuple[int, int]:
    return sum(x.unexplained for x in r.runs), sum(x.refusals for x in r.runs)


def t2(r: Results) -> tuple[int, int]:
    """(seeds whose good Decembers are all above the line, seeds with one)."""
    seeds = [x for x in r.runs if x.decembers]
    return sum(all(c > x.line for _, c in x.decembers) for x in seeds), len(seeds)


def t3(r: Results) -> tuple[int, int]:
    """Seeds on which the key person leaves: without a release fee, and with one."""
    return sum(x.key_left[0] for x in r.runs), sum(x.key_left[1] for x in r.runs)


def pooled(r: Results) -> tuple[int, int]:
    """Every approach that took someone: without a release fee, and with one."""
    return sum(x.left_plain for x in r.runs), sum(x.left_release for x in r.runs)


def t4(r: Results) -> float | None:
    medians = [statistics.median(x.chemistry) for x in r.runs if x.chemistry]
    return statistics.median(medians) if medians else None


def met(r: Results) -> dict[str, bool]:
    bad, n = t1(r)
    good, of = t2(r)
    plain, release = t3(r)
    gone = pooled(r)
    median = t4(r)
    return {
        "t1": n > 0 and bad == 0,
        "t2": of > 0 and good >= T2_SEEDS * len(r.runs),
        "t3": plain > 0 and release <= T3_SHARE * plain and gone[1] <= T3_SHARE * gone[0],
        "t4": median is not None and round(median, 1) != 0,
    }


def _ok(flag: bool) -> str:
    return "met" if flag else "MISSED"


def report(r: Results) -> str:
    ok = met(r)
    bad, n = t1(r)
    good, of = t2(r)
    plain, release = t3(r)
    people = sum(x.approached for x in r.runs)
    gone = pooled(r)
    median = t4(r)
    lows = [min(c for _, c in x.decembers) for x in r.runs if x.decembers]
    example = next((x.example for x in r.runs if x.example), "none")
    return "\n".join(
        [
            f"M77 targets (formulas.md 71.7), seeds {r.runs[0].seed}-{r.runs[-1].seed}, "
            f"{STRATEGY}, {MONTHS} months",
            f"1. No unexplained no: {bad} of {n} refusals without a reason (0): {_ok(ok['t1'])}",
            f"   At playtest 8's {PLAYTEST:.0f} confidence: {example}",
            f"2. Meeting the year keeps the IPO open: {good} of {of} seeds with a good December "
            f"stay above {r.runs[0].line:.0f} in all of them (at least "
            f"{T2_SEEDS * len(r.runs):.0f}); lowest per seed "
            f"{', '.join(f'{v:.0f}' for v in lows)}: {_ok(ok['t2'])}",
            f"3. A release clause holds people: the key person leaves on {plain} seeds without and "
            f"{release} with a fee of {RELEASE}x pay (at most half); {gone[0]} and {gone[1]} of "
            f"{people} approaches over the runs (at most half): {_ok(ok['t3'])}",
            f"4. Chemistry shows: the median team at month {CHEMISTRY_AT} is "
            f"{'n/a' if median is None else f'{median:+.1f}%'} (not 0.0%): {_ok(ok['t4'])}",
        ]
    )


if __name__ == "__main__":
    print(report(run()))
