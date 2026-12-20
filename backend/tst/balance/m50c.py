"""M50c (the 1995 start, formulas.md 60.8-60.11): readings and the 2000 guard.

The guard (brief, "Lane"): 2000, 2008 and 2010 games are identical to `main` before M50c. M50b's
fixture already holds a 2008 and a 2010 game; `tests/fixtures/m50c_identity_hashes.json` adds a
2000 game the same way (M30's strategies full_integrator and research_heavy on seeds 1-3, 120
months, every month's full-state digest), recorded on `main` before any M50c change
(`uv run python -m tst.balance.m50c --write-identity`).
"""

from __future__ import annotations

import itertools
import json
import sys
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import median
from typing import Final

from tst.balance import m30, m50, m50b
from tst.balance.game import PLAYER, Game
from tst.sim.calendar import format_turn, ym_to_turn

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


# --- Sub-task 6: the 1995 founder's scripts (60.11) --------------------------------------------

# A 1995 founder builds in a market open in 1995: B2B software (v1's first product) waits for
# the Hosted software era (March 1999). It builds v1's developer tools for small and mid-size
# buyers (Sitecraft).
WEB_FIRST: Final = ("Sitecraft", "dev_tools", ("smb", "mid_market"))
# the boom's rounds, larger than steady's ($1.5M seed, $6M A): $3M seed, $10M A, $25M B, $60M C
BOOM_ROUNDS: Final = {
    "seed": 300_000_000,
    "a": 1_000_000_000,
    "b": 2_500_000_000,
    "c": 6_000_000_000,
}
CAMPAIGN_CORE: Final = 3  # people the founder keeps when runway is short (M50b's campaign core)


def web_product(game: Game) -> None:
    """The first product in WEB_FIRST's market, at reference prices, built by the root team
    (strategies.ensure_product's steps)."""
    from tst.balance.strategies import _products
    from tst.sim.actions.products import AssignUnit, CreateProduct, SetPrice

    if _products(game):
        return
    name, category, segments = WEB_FIRST
    product_id = game.state.next_ids.product
    if not game.act(CreateProduct(game.founder_id, name, category, segments)):
        return
    for market in game.loaded.game_data.category(category).markets:
        if market.segment in segments:
            game.act(
                SetPrice(game.founder_id, product_id, market.segment, market.reference_price_cents)
            )
    game.act(AssignUnit(game.founder_id, product_id, None))


def boom_sensible(game: Game) -> None:
    """The sensible 1995 founder: v1's steady (seed, Series A, growth while runway allows, a
    second product at $5M ARR, the IPO when eligible) in a 1995 market, raising Series B and C
    as the boom allows, and cutting to a core when runway is short (M50b's bust plan)."""
    from tst.balance.strategies import fundraise, steady

    web_product(game)
    fundraise(game, BOOM_ROUNDS, pick="pre", seed_ok=_launched(game))  # before steady's own
    steady(game)
    m50b.cut_when_short(game, CAMPAIGN_CORE)


BOOM_SERIES: Final = {"a": 1_000_000_000, "b": 2_500_000_000}  # 60.11 T2: then the IPO, not a C


def boom_raiser(game: Game) -> None:
    """60.11 target 2's sensible plan on Cash out before the crash's company: raise the Series A
    and B as the boom allows (best pre-money), then Cash out's sensible plan (the IPO when
    eligible; a listing, not a Series C, follows the B)."""
    from tst.balance.strategies import fundraise

    fundraise(game, BOOM_SERIES, pick="pre")
    cash_out_sensible(game)


LOSS_HIRES: Final = 2  # people a month the loss-making plan adds (blitzscale's pace)


def loss_making_lister(game: Game) -> None:
    """60.11 target 3's plan: list on a loss-making plan. Blitzscale's rounds (every round as
    soon as allowed, largest amount) until the listing, two hires a month whatever the runway,
    marketing at 40% of revenue, and the IPO when eligible; it never cuts and raises no private
    round once listed: the dot-com plan that bets on the market staying open."""
    from tst.balance.strategies import (
        BLITZ_MARKETING,
        BLITZ_MARKETING_MIN,
        BLITZ_ROUNDS,
        accept_bridges,
        fundraise,
        go_public,
        headcount,
        hire,
        last_revenue,
        launch_ready,
        set_marketing,
    )
    from tst.sim.state import public_of

    if public_of(game.state, PLAYER) is None:  # private money until the listing, then none
        accept_bridges(game)
        fundraise(game, BLITZ_ROUNDS, pick="amount")
    launch_ready(game)
    hire(game, headcount(game) + LOSS_HIRES, per_month=LOSS_HIRES)  # whatever the runway
    set_marketing(game, max(BLITZ_MARKETING_MIN, round(BLITZ_MARKETING * last_revenue(game))))
    go_public(game)


def _launched(game: Game) -> bool:
    return any(p.launched_turn is not None for p in game.state.company_products(PLAYER))


# --- Sub-task 6: the targets (formulas.md 60.11), printed ---------------------------------------

SEEDS: Final = tuple(range(1, 11))
JAN_2000: Final = ym_to_turn(2000, 1)
BOOM_END: Final = ym_to_turn(2000, 3)  # T2: rounds closed before the NASDAQ peak
BOOM_RISES: Final = 7  # T2: rising valuations on >= 7 of 10
BUST_END: Final = ym_to_turn(2003, 12)  # T3: failed by the end of 2003
BUST_FAILS: Final = 6  # T3: the loss-making lister fails on >= 6 of 10
CAMPAIGN_SEEDS: Final = (1, 2, 3)  # T4
CAMPAIGN_END: Final = ym_to_turn(2024, 12)  # a 1995 campaign's standard end
MONTH_BUDGET_MS: Final = 1000.0  # T4: every month under 1,000 ms (Reece's rule, M60)
FAILED_STATES: Final = ("bankrupt", "founder_removed")


def world_job(job: tuple[int, int]) -> dict[int, m50b.Snapshot]:
    """An idle world from January of `year`: snapshots in January 2000, 2008 and 2010."""
    seed, year = job
    game = m50.start(seed, year)
    out: dict[int, m50b.Snapshot] = {}
    marks = (JAN_2000, m50b.JAN_2008, m50b.JAN_2010)
    while game.state.turn <= m50b.JAN_2010:
        if game.state.turn in marks:
            out[game.state.turn] = m50b.snapshot(game)
        if game.state.turn == m50b.JAN_2010:
            break
        game.turn()
    return out


def history_readings(seeds: Sequence[int] = SEEDS, workers: int = 4) -> list[m50.Reading]:
    """60.11 target 1: a 1995 world against a 2000, a 2008 and a 2010 world in their first
    month (the median of each seed's median ratio; M50b's band)."""
    years = (1995, 2000, 2008, 2010)
    plan = [(s, y) for s in seeds for y in years]
    with ProcessPoolExecutor(workers) as pool:
        runs = dict(zip(plan, pool.map(world_job, plan), strict=True))
    out = []
    for at, later in ((JAN_2000, 2000), (m50b.JAN_2008, 2008), (m50b.JAN_2010, 2010)):
        for label, pick in (
            ("category sizes", lambda s: s.markets),
            ("named rivals' customers", lambda s: s.customers),
        ):
            per_seed = [
                r
                for s in seeds
                if (r := m50b._ratio(pick(runs[(s, 1995)][at]), pick(runs[(s, later)][at])))
                is not None
            ]
            v = median(per_seed) if per_seed else None
            lo, hi = m50b.BAND
            out.append(
                m50.Reading(
                    "60.11 T1",
                    f"{label}, {format_turn(at)} in a 1995 game over a {later} game",
                    v,
                    f"{lo}-{hi}x",
                    None if v is None else lo <= v <= hi,
                )
            )
    return out


def _rising(game: Game) -> bool:
    """Every round closed before March 2000 priced above the one before, none a down round."""
    rounds = [
        r
        for r in game.state.company_rounds(PLAYER)
        if r.status == "closed" and r.closed_turn is not None and r.closed_turn < BOOM_END
    ]
    prices = [r.price for r in sorted(rounds, key=lambda r: (r.closed_turn or 0, r.id))]
    return (
        len(prices) >= 2
        and all(p is not None for p in prices)
        and all(b > a for a, b in itertools.pairwise(prices))  # type: ignore[operator]
        and not any(r.down_round for r in rounds)
    )


def boom_job(seed: int) -> tuple[int, bool, str]:
    """60.11 T2: the boom raiser on Cash out's company, January 1998 to February 2000."""
    from tst.balance import m51

    game = m51.start_scenario(m30.loaded(), CASH_OUT, seed)
    while game.state.turn < BOOM_END and not game.state.ended:
        boom_raiser(game)
        game.turn()
    series = ", ".join(
        f"{r.series} {format_turn(r.closed_turn or 0)}"
        for r in game.state.company_rounds(PLAYER)
        if r.status == "closed"
    )
    return seed, _rising(game), series


def bust_job(seed: int) -> tuple[int, bool, str]:
    """60.11 T3: the loss-making lister on Cash out's company to its verdict (December 2002):
    failed when bankrupt, its founder removed, or insolvent at the deadline."""
    from tst.balance import m51
    from tst.sim.state import public_of

    game = m51.start_scenario(m30.loaded(), CASH_OUT, seed)
    run = m51.play(game, loss_making_lister, CASH_OUT, seed, "loss_making")
    listed = public_of(game.state, PLAYER)
    state = game.state.save_meta.game_state
    insolvent = game.cash < 0
    failed = state in FAILED_STATES or insolvent
    when = format_turn(listed.listed_turn) if listed is not None else "not listed"
    return seed, failed, f"listed {when}; {state}; {run.result}; cash ${game.cash // 100:,}"


def target_readings(
    seeds: Sequence[int] = SEEDS, workers: int = 4
) -> tuple[list[m50.Reading], str]:
    with ProcessPoolExecutor(workers) as pool:
        booms = list(pool.map(boom_job, seeds))
        busts = list(pool.map(bust_job, seeds))
    rises = sum(1 for _, ok, _ in booms if ok)
    fails = sum(1 for _, ok, _ in busts if ok)
    n = len(seeds)
    readings = [
        m50.Reading(
            "60.11 T2",
            "the boom raiser's rounds to March 2000 at rising prices (Cash out's company)",
            float(rises),
            f">= {BOOM_RISES}/{n}",
            rises >= BOOM_RISES * n / 10,
        ),
        m50.Reading(
            "60.11 T3",
            "the loss-making 1999 lister fails by the end of 2002 (Cash out's company)",
            float(fails),
            f">= {BUST_FAILS}/{n}",
            fails >= BUST_FAILS * n / 10,
        ),
    ]
    lines = "\n".join(
        [f"T2 seed {s}: {'rising' if ok else 'not rising'}: {t}" for s, ok, t in booms]
        + [f"T3 seed {s}: {'failed' if ok else 'survived'}: {t}" for s, ok, t in busts]
    )
    return readings, lines


def campaign_job(seed: int) -> tuple[int, int, str, float]:
    """(seed, last month played, game state, slowest month in ms) of a 1995 campaign to
    December 2024, played by M50b's campaign founder (steady, cutting when short) with a web
    first product (an exception fails the run; a bankrupt founder ends it early and is
    reported)."""
    import time

    game = m50.start(seed, 1995)
    worst = 0.0
    while game.state.turn <= CAMPAIGN_END and not game.state.ended:
        web_product(game)
        m50b.campaign_script(game)
        began = time.perf_counter()  # tunable-exempt: a balance run's timing, never the sim's
        game.turn()
        worst = max(worst, (time.perf_counter() - began) * 1000)
    return seed, game.state.turn - 1, game.state.save_meta.game_state, worst


def campaign_readings(
    seeds: Sequence[int] = CAMPAIGN_SEEDS, workers: int = 1
) -> tuple[list[m50.Reading], str]:
    """60.11 target 4: a 1995 campaign plays to December 2024 with no error, every month under
    1,000 ms (run alone: workers=1 times one game at a time)."""
    with ProcessPoolExecutor(workers) as pool:
        runs = list(pool.map(campaign_job, seeds))
    full = sum(1 for _, last, _, _ in runs if last >= CAMPAIGN_END)
    worst = max(w for *_, w in runs)
    lines = ", ".join(
        f"seed {s}: {format_turn(t)} ({g}, slowest {w:.0f} ms)" for s, t, g, w in runs
    )
    return [
        m50.Reading(
            "60.11 T4",
            f"1995 campaigns ({m50b.CAMPAIGN_STRATEGY}, web first) to December 2024, no error",
            float(full),
            f"{len(seeds)}/{len(seeds)}",
            full == len(seeds),
        ),
        m50.Reading(
            "60.11 T4",
            "the slowest month of those campaigns, ms (one game at a time)",
            worst,
            f"< {MONTH_BUDGET_MS:.0f}",
            worst < MONTH_BUDGET_MS,
        ),
    ], lines


def report(seeds: Sequence[int] = SEEDS, workers: int = 4, campaign: bool = True) -> str:
    readings = history_readings(seeds, workers)
    more, lines = target_readings(seeds, workers)
    readings += more
    if campaign:
        extra, camp = campaign_readings()
        readings += extra
        lines += "\n" + camp
    return f"{m50.table(readings)}\n{lines}\n"


if __name__ == "__main__":
    if "--write-identity" in sys.argv:
        identity_write(identity_hashes(workers=4))
    if "--write-history" in sys.argv:
        write_history(history_all())
    if "--report" in sys.argv:
        print(report(campaign="--no-campaign" not in sys.argv))
