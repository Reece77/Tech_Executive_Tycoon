"""M65's tutorial runs: each chapter played from its own start by a sensible and a passive
script on seeds 1-10. Target (the brief, sub-task 3): the sensible script completes every
chapter on at least 9 of 10 seeds within its deadline, and the passive one on none.

Each start is built as `create_save` builds a tutorial save (`new_game` in the world's first
year, then `start_mode` with the chapter's "tutorial/<key>" scenario), held in memory as a
`Game`. The scripts act only through `Game.act`, so every rule applies; none edits state."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Final

from tst.balance.game import PLAYER, Game
from tst.balance.strategies import (
    STEADY_MARKETING,
    STEADY_MARKETING_MIN,
    appoint_executives,
    ensure_product,
    hire,
    last_revenue,
    launch_ready,
    set_marketing,
    steady,
)
from tst.loader import LoadedData
from tst.sim.actions import SetPrice
from tst.sim.ledger import apply_entries
from tst.sim.mna import deals
from tst.sim.mna.models import OPEN_DEALS
from tst.sim.modes import scenarios as sc
from tst.sim.modes import tutorial
from tst.sim.modes.world import start_mode
from tst.sim.rng import RngFactory
from tst.sim.setup import DEFAULT_FOUNDER, new_game

CHAPTERS: Final = (
    "found_and_ship",
    "series_a",
    "rival_war",
    "scale_to_ipo",
    "first_acquisition",
)
SEEDS: Final = tuple(range(1, 11))
SENSIBLE_MIN: Final = 9  # the sensible script's completions of 10, at least
PASSIVE_MAX: Final = 0  # the passive one's, at most

log = logging.getLogger(__name__)

type Script = Callable[[Game], None]


def start_chapter(loaded: LoadedData, key: str, seed: int) -> Game:
    """The chapter's start as a new tutorial save has it, in memory."""
    data = loaded.game_data
    ch = tutorial.chapter(data, key)
    background = data.scenario(ch.background)
    assert background is not None
    founder = sc.founder_spec(ch, DEFAULT_FOUNDER)
    state, entries = new_game(
        save_name="balance",
        master_seed=seed,
        scenario=background,
        difficulty="standard",
        company_name="Tutorial Co",
        founder=founder,
        balance=loaded.balance,
        data=data,
        start_year=sc.world_year(ch),
        hq_city=ch.hq_city,
        family=sc.family_spec(ch),
    )
    spec = sc.scenario_spec(ch.key, data)
    state, opening = start_mode(
        state, entries, spec, founder, RngFactory(seed), loaded.balance, data
    )
    game = Game(loaded, state, dict(apply_entries({}, opening)))
    game.record_value()
    return game


@dataclass(frozen=True, slots=True)
class Run:
    key: str
    seed: int
    script: str
    result: str | None
    result_turn: int | None
    note: str = ""


def play(game: Game, script: Script, key: str, seed: int, name: str) -> Run:
    while game.state.mode is not None and game.state.mode.result is None and not game.state.ended:
        script(game)
        game.turn()
    mode = game.state.mode
    return Run(
        key,
        seed,
        name,
        mode.result if mode is not None else None,
        mode.result_turn if mode is not None else None,
    )


# --- The scripts -----------------------------------------------------------------------------


def passive(game: Game) -> None:
    """Keeps what the chapter gave and does nothing."""


def _first(game: Game) -> int | None:
    products = [p for p in game.state.company_products(PLAYER) if p.status != "retired"]
    return products[0].id if products else None


def _reprice(game: Game, share: float) -> None:
    """Every segment of the first product at `share` of the reference price, once."""
    if game.notes.get("repriced"):
        return
    pid = _first(game)
    if pid is None:
        return
    cat = game.state.product(pid)
    assert cat is not None
    category = game.loaded.game_data.category(cat.category)
    for seg in game.state.segments_of(pid):
        market = next(m for m in category.markets if m.segment == seg.segment)
        game.act(
            SetPrice(game.founder_id, pid, seg.segment, round(market.reference_price_cents * share))
        )
    game.notes["repriced"] = True


FOUND_HIRES: Final = 3  # chapter 1: engineers first, then go-to-market
FOUND_MARKETING: Final = 1_000_000  # $10,000 a month once live


def found_and_ship(game: Game) -> None:
    """A B2B product at reference prices, three hires (interviewed, 1.05x the ask), launch when
    the bars are met, $10,000 a month of marketing once live."""
    ensure_product(game, 0)
    launch_ready(game)
    hire(game, FOUND_HIRES, per_month=2)
    if any(p.status == "live" for p in game.state.company_products(PLAYER)):
        set_marketing(game, FOUND_MARKETING)


def series_a(game: Game) -> None:
    """Reference prices, then v1's steady script (a seed at launch, marketing, hiring)."""
    _reprice(game, 1.0)
    steady(game)


RIVAL_PRICE: Final = 0.8  # chapter 3: the answer, 80% of the reference price


def rival_war(game: Game) -> None:
    """A price answer (80% of the reference), then steady's marketing and hiring."""
    _reprice(game, RIVAL_PRICE)
    steady(game)


def scale_to_ipo(game: Game) -> None:
    """A second region at once, executives in their seats (the COO from the start), then
    steady's growth and the IPO when eligible."""
    from tst.balance.strategies_v2 import launch_region

    if not game.notes.get("region") and launch_region(game):
        game.notes["region"] = True
    appoint_executives(game)
    steady(game)


def _talk(game: Game, target: int, budget: int) -> bool:
    """M67r-B (review 11 item 19): the chapter teaches M47's negotiation, so the bid goes
    through it: the talks opened on the target, closed by Skip (the median outcome, 58.4),
    integrated at closing, when the opening the player is shown fits the budget. True once the
    deal is agreed."""
    from tst.sim.errors import SimError
    from tst.sim.negotiation import deals as nd
    from tst.sim.negotiation import engine

    b = game.loaded.balance
    rng = RngFactory(game.state.save_meta.master_seed)
    params = {"target_id": target, "mode": "integrate"}
    try:
        deal = nd.deal_for(
            game.state, "acquisition", params, rng, game.balances, b, game.loaded.game_data
        )
    except SimError:
        return False
    skills, persona = nd.negotiator(game.state, b)
    neg = engine.open_negotiation(
        deal.ref, rng, game.state.turn, engine.skill_factor(skills, b.negotiation), persona, 0, b
    )
    # M71r-A (review 12 R12-08): decided on what the player is shown, the opening (Skip's
    # price, hidden until Skip, is never above it), then closed by Skip
    if neg.opening[0] > budget:
        return False
    terms = engine.skip_terms(neg, b.negotiation)
    game.act(nd.agreement(deal, terms, game.founder_id, deal.ref.terms[0].base))
    return any(
        d.target_id == target and d.acquirer_id == PLAYER and d.status in OPEN_DEALS
        for d in game.state.deals
    )


def first_acquisition(game: Game) -> None:
    """Each month until a deal is agreed, before anything else takes the founder's energy:
    talks with the cheapest selling startup in its markets small enough to integrate, closed
    at their median (Skip) within half the cash (M67r-B: through the negotiation the chapter
    teaches); then steady."""
    _buy_one(game)
    steady(game)


def _buy_one(game: Game) -> None:
    from tst.sim.mna.integration import can_integrate

    if any(a.acquirer_id == PLAYER for a in game.state.acquisitions):
        return
    if any(d.acquirer_id == PLAYER and d.status in OPEN_DEALS for d in game.state.deals):
        return
    b, g = game.loaded.balance, game.loaded.game_data
    mine = {p.category for p in game.state.company_products(PLAYER)}
    startups = [
        c
        for c in game.state.rivals()
        if c.parent_id is None
        and c.mrr_history
        and c.mrr_history[-1] > 0
        and any(p.category in mine for p in game.state.company_products(c.id))
        and can_integrate(game.state, c.id, b)
    ]
    ranked = sorted(
        startups,
        key=lambda c: (deals.estimate_cents(game.state, PLAYER, c.id, game.balances, b, g), c.id),
    )
    budget = game.cash // 2
    for c in ranked:
        estimate = deals.estimate_cents(game.state, PLAYER, c.id, game.balances, b, g)
        if estimate > budget:
            return
        _talk(game, c.id, budget)
        return  # one target a month


def rival_war_coached(game: Game) -> None:
    """M67r-B (review 11 item 19): the coach's one answer and nothing else: marketing at a
    fifth of revenue (steady's level), no repricing and no hiring."""
    set_marketing(game, max(STEADY_MARKETING_MIN, round(STEADY_MARKETING * last_revenue(game))))


# M67r-B (review 11 item 19): each chapter's `coached` script does only what the coach's
# hints name, one answer per step. Chapters 1, 2, 4 and 5's sensible scripts already do
# exactly that (their hints name one way each); chapter 3's names marketing alone.
SCRIPTS: Final[dict[str, dict[str, Script]]] = {
    "found_and_ship": {"sensible": found_and_ship, "coached": found_and_ship, "passive": passive},
    "series_a": {"sensible": series_a, "coached": series_a, "passive": passive},
    "rival_war": {"sensible": rival_war, "coached": rival_war_coached, "passive": passive},
    "scale_to_ipo": {"sensible": scale_to_ipo, "coached": scale_to_ipo, "passive": passive},
    "first_acquisition": {
        "sensible": first_acquisition,
        "coached": first_acquisition,
        "passive": passive,
    },
}


def progress(game: Game, key: str) -> str:
    """The chapter's steps at the end, for the table."""
    got = tutorial.steps(game.state, game.loaded.balance, game.loaded.game_data)
    if got is None:
        return ""
    _, done = got
    cust = tutorial.customers(game.state, PLAYER)
    arr = (game.state.player.mrr_history[-1] if game.state.player.mrr_history else 0) * 12
    ticks = " ".join(f"{s.step.key}{'+' if s.done else '-'}" for s in done)
    return f"{ticks} cust {cust:,.0f} arr ${arr / 100:,.0f}"


def run_one(loaded: LoadedData, key: str, seed: int, script: str) -> Run:
    game = start_chapter(loaded, key, seed)
    run = play(game, SCRIPTS[key][script], key, seed, script)
    note = progress(game, key)
    log.info("%s %s seed %d: %s (%s)", key, script, seed, run.result, note)
    return replace(run, note=note)


_LOADED: LoadedData | None = None


def _worker(job: tuple[str, int, str]) -> Run:
    from tst.config import get_settings
    from tst.loader import load_all

    global _LOADED
    if _LOADED is None:
        _LOADED = load_all(get_settings().data_dir)
    return run_one(_LOADED, *job)


def run_table(
    keys: tuple[str, ...] = CHAPTERS,
    seeds: tuple[int, ...] = SEEDS,
    scripts: tuple[str, ...] = ("sensible", "coached", "passive"),
    workers: int = 4,
) -> list[Run]:
    from multiprocessing import get_context

    jobs = [(k, s, x) for k in keys for x in scripts for s in seeds if not _alias(k, x)]
    with get_context("spawn").Pool(workers) as pool:
        return list(pool.imap(_worker, jobs))


def _alias(key: str, script: str) -> bool:
    """A chapter's coached script that is its sensible one runs once, as `sensible`."""
    return script == "coached" and SCRIPTS[key]["coached"] is SCRIPTS[key]["sensible"]


def coverage(runs: list[Run]) -> list[str]:
    """M67r-B (review 11 R11-11): every chapter x script x seed ran once, or what is missing
    or doubled (an empty table never passes)."""
    want = {
        (k, x, s)
        for k in CHAPTERS
        for x in ("sensible", "coached", "passive")
        for s in SEEDS
        if not _alias(k, x)
    }
    got = [(r.key, r.script, r.seed) for r in runs]
    missing = sorted(want - set(got))
    doubled = sorted({g for g in got if got.count(g) > 1})
    return [f"missing {m}" for m in missing] + [f"doubled {d}" for d in doubled]


def target(runs: list[Run]) -> list[tuple[str, int, int, int, bool]]:
    """(chapter, sensible, coached, passive completions, met) per chapter: the sensible and
    the coached scripts (one answer each, as the coach names it) each complete on at least
    SENSIBLE_MIN seeds, the passive one on at most PASSIVE_MAX."""
    out = []
    for key in CHAPTERS:
        mine = [r for r in runs if r.key == key and r.result == "success"]
        won = sum(1 for r in mine if r.script == "sensible")
        coached = won if _alias(key, "coached") else sum(1 for r in mine if r.script == "coached")
        idle = sum(1 for r in mine if r.script == "passive")
        met = won >= SENSIBLE_MIN and coached >= SENSIBLE_MIN and idle <= PASSIVE_MAX
        out.append((key, won, coached, idle, met))
    return out


def report(runs: list[Run]) -> str:
    lines = [
        f"M65 tutorial: sensible and coached complete >= {SENSIBLE_MIN}/10, passive <= "
        f"{PASSIVE_MAX}/10",
        "",
        "| Chapter | Sensible | Coached | Passive | |",
        "| --- | --- | --- | --- | --- |",
    ]
    for key, won, coached, idle, ok in target(runs):
        lines.append(f"| {key} | {won}/10 | {coached}/10 | {idle}/10 | {'ok' if ok else 'MISS'} |")
    lines += [f"- {c}" for c in coverage(runs)]
    lines.append("")
    for r in runs:
        lines.append(f"- {r.key} {r.script} {r.seed}: {r.result} @{r.result_turn} {r.note}")
    return "\n".join(lines)
