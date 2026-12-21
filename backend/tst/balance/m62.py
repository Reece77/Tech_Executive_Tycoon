"""M62's balance runs (docs/formulas.md 67.8): rivals with strategies on seeds 1-10.

Each seed plays the do-nothing game to January 2026 (where 67 begins; target 0 is 41.8 target
1's history, tests/balance/test_m28_history.py), then three branches from that state:

- the decade: 2026-2035 played on, read each month for research and each January for prices
  and the analysts' guess at average and weak skill (targets 1 and 4). A rival's research share
  counts the months it had a research domain (21.6's needs: only rivals in a tech-tree domain
  can research), and pairs compare rivals with at least a year of such months;
- the undercut: the player sells a copy of a cost leader's product in its core category at 80%
  of its price; a price war against the player within 12 months (target 2);
- the bid: the player makes a hostile bid for a rival (its relation event, 67.5); the relation
  three years later (target 3).

V5.cells, V5.cats, M51.T2.hard_rivals and V2/V4 are read by their own suites (weekly and
nightly), whose known-miss rows M62 owns (tst/balance/known_misses.py)."""

from __future__ import annotations

import copy
import statistics
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field, replace
from typing import Final

from tst.balance.game import PLAYER, Game
from tst.balance.m28 import loaded
from tst.sim.calendar import MONTHS_PER_YEAR
from tst.sim.research.rivals import research_needs, researching
from tst.sim.rivals.setup import main_category
from tst.sim.rivals.strategy.archetypes import archetype_key, eligible
from tst.sim.rivals.strategy.guess import guess, observed_index
from tst.sim.rivals.strategy.ledger import relate, score, stance
from tst.sim.rng import RngFactory
from tst.sim.state import GameState, with_product, with_product_segment

SEEDS: Final = tuple(range(1, 11))
FROM_TURN: Final = 192  # January 2026 (balance strategy.from_turn)
DECADE: Final = 120  # 2026-2035
UNDERCUT: Final = 0.80  # the player's price x the cost leader's (67.8 target 2)
UNDERCUT_MONTHS: Final = 12
BID_MONTHS: Final = 36
AVERAGE_SKILL: Final = 10.5  # strategy.guess.mid_skill: average analysts
WEAK_SKILL: Final = 5.0  # weak analysts (67.8 target 4)
# 67.8's bands
DIVERGE_PRICE: Final = 0.15
DIVERGE_RESEARCH: Final = 0.30
BITE_SEEDS: Final = 6
MEMORY_SEEDS: Final = 7
FAIR: Final = (0.60, 0.85)
RESEARCH_MONTHS: Final = 12  # months with a research domain for a rival's research share


@dataclass
class SeedResult:
    seed: int
    price_gaps: list[float] = field(default_factory=list)  # per pair of differing archetypes
    research_gaps: list[float] = field(default_factory=list)
    war: bool = False
    war_target: str = ""
    remembered: bool = False
    bid_score: float = 0.0
    right_average: int = 0
    right_weak: int = 0
    guesses: int = 0
    switches: int = 0
    research_share: dict[str, list[float]] = field(default_factory=dict)  # by archetype


def _copy(game: Game) -> Game:
    state, balances = copy.deepcopy((game.state, game.balances))
    return Game(loaded=game.loaded, state=state, balances=balances)


def start_2026(seed: int) -> Game:
    from tst.balance.game import start_game

    game = start_game(loaded(), seed)
    while game.state.turn < FROM_TURN:
        game.turn()
    return game


def _price_ratio(state: GameState, company_id: int, category: str) -> float | None:
    data = loaded().game_data
    ratios = []
    for product in state.company_products(company_id):
        if product.status != "live" or product.category != category:
            continue
        for seg in state.segments_of(product.id):
            if seg.price_cents:
                ref = data.category(category).market(seg.segment).reference_price_cents
                if ref > 0:
                    ratios.append(seg.price_cents / ref)  # money-exact: ratio
    return statistics.median(ratios) if ratios else None


def decade(game: Game, result: SeedResult) -> None:
    """Targets 1 and 4: 2026-2035, research months each month, prices and guesses in January."""
    b, data = game.loaded.balance, game.loaded.game_data
    months: dict[int, int] = {}
    running: dict[int, int] = {}
    prices: dict[int, list[float]] = {}
    core_of: dict[int, str] = {}
    held: dict[int, str] = {}
    rng = RngFactory(game.state.save_meta.master_seed)
    for _ in range(DECADE):
        game.turn()
        state = game.state
        for c in state.rivals():
            if not eligible(c):
                continue
            key = archetype_key(state, c, data)
            if key is None:
                continue
            if research_needs(state, c, b, data):  # a month it could research (21.6)
                months[c.id] = months.get(c.id, 0) + 1
                running[c.id] = running.get(c.id, 0) + researching(state, c.id)
            if held.get(c.id, key) != key:
                result.switches += 1
            held[c.id] = key
        if state.turn % MONTHS_PER_YEAR:
            continue
        index = observed_index(state, b.strategy.guess.window)
        for c in state.rivals():
            key = held.get(c.id)
            if key is None or not eligible(c):
                continue
            core = main_category(state, c.id)
            if core is not None:
                core_of[c.id] = core
                ratio = _price_ratio(state, c.id, core)
                if ratio is not None:
                    prices.setdefault(c.id, []).append(ratio)
            moves = index.get(c.id, {})
            avg = guess(state, c, rng, b, data, moves, AVERAGE_SKILL)
            if avg.archetype is None:
                continue
            weak = guess(state, c, rng, b, data, moves, WEAK_SKILL)
            result.guesses += 1
            result.right_average += avg.archetype == key
            result.right_weak += weak.archetype == key
    ids = sorted(c for c in held if c in core_of and c in prices)
    can = {c for c in ids if months.get(c, 0) >= RESEARCH_MONTHS}
    for cid in sorted(can):
        result.research_share.setdefault(held[cid], []).append(running[cid] / months[cid])
    for i, a in enumerate(ids):
        for o in ids[i + 1 :]:
            if core_of[a] != core_of[o] or held[a] == held[o]:
                continue
            pa, po = statistics.median(prices[a]), statistics.median(prices[o])
            result.price_gaps.append(abs(pa - po) / min(pa, po))
            if a in can and o in can:  # both could research for a year or more
                ra, ro = running[a] / months[a], running[o] / months[o]
                result.research_gaps.append(abs(ra - ro))


def place_undercut(game: Game) -> bool:
    """Target 2's setup: the player sells a copy of the largest cost leader's best live core
    product, priced at 80% of its price in each segment (also tools/e2e_m62_save.py).

    M72 (rule 2): only a software product, which the player can sell with no factory,
    network, licence or studio, as a sensible player would. In M72's world a devices maker is
    the largest cost leader on seeds 3 and 6; selling its hardware at 80% of its price
    bankrupted the player by April 2026 (and a telecom line needs spectrum). On main every
    seed picks a software product, so main's readings are unchanged."""
    state = game.state
    data = game.loaded.game_data
    best: tuple[float, int, int] | None = None
    for c in state.rivals():
        if archetype_key(state, c, data) != "cost_leader":
            continue
        core = main_category(state, c.id)
        if (
            core is None
            or data.category(core).family is not None
            or data.category(core).sells_units
        ):
            continue  # software only: no factory, network, licence or studio needed
        for p in state.company_products(c.id):
            if p.category != core or p.status != "live":
                continue
            served = sum(s.customers for s in state.segments_of(p.id) if s.price_cents)
            if served > 0 and (best is None or (served, -p.id) > (best[0], -best[2])):
                best = (served, c.id, p.id)
    if best is None:
        return False
    product = state.product(best[2])
    assert product is not None
    pid, ids = state.next_ids.take("product")
    state = with_product(
        state.evolve(next_ids=ids),
        replace(product, id=pid, company_id=PLAYER, name="Undercut", created_turn=state.turn),
    )
    for seg in state.segments_of(product.id):
        if seg.price_cents:
            price = max(1, int(seg.price_cents * UNDERCUT))  # money-exact: ratio
            state = with_product_segment(
                state, replace(seg, product_id=pid, price_cents=price, customers=0.0)
            )
    game.state = state
    return True


def undercut(game: Game, result: SeedResult) -> None:
    """Target 2: a price war against the player within 12 months of the undercut."""
    if not place_undercut(game):
        return
    for _ in range(UNDERCUT_MONTHS):
        game.turn()
        for w in game.state.rival_strategy.wars:
            if w.target_id == PLAYER and w.start_turn >= FROM_TURN:
                result.war = True
                result.war_target = game.state.company(w.company_id).name
                return


def bid(game: Game, result: SeedResult) -> None:
    """Target 3: the player's hostile bid for the largest strategic rival by home customers."""
    state = game.state
    b, data = game.loaded.balance, game.loaded.game_data
    rivals = [c for c in state.rivals() if archetype_key(state, c, data) is not None]
    target = max(
        rivals,
        key=lambda c: (
            sum(s.customers for p in state.company_products(c.id) for s in state.segments_of(p.id)),
            -c.id,
        ),
    )
    game.state = relate(state, PLAYER, target.id, "hostile_bid", b)
    for _ in range(BID_MONTHS):
        game.turn()
    result.bid_score = score(game.state, PLAYER, target.id)
    result.remembered = stance(result.bid_score, b) in ("hostile", "cool")


def run_seed(seed: int) -> SeedResult:
    base = start_2026(seed)
    result = SeedResult(seed)
    undercut(_copy(base), result)
    bid(_copy(base), result)
    decade(base, result)
    return result


def run(seeds: Sequence[int] = SEEDS, workers: int = 4) -> list[SeedResult]:
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(run_seed, seeds))


@dataclass(frozen=True)
class Target:
    key: str
    ok: bool
    reading: str

    def __str__(self) -> str:
        return f"{self.key:<16} {'met ' if self.ok else 'MISS'}  {self.reading}"


def targets(results: Sequence[SeedResult]) -> list[Target]:
    prices = [g for r in results for g in r.price_gaps]
    research = [g for r in results for g in r.research_gaps]
    guesses = sum(r.guesses for r in results) or 1
    avg = sum(r.right_average for r in results) / guesses
    weak = sum(r.right_weak for r in results) / guesses
    wars = sum(r.war for r in results)
    kept = sum(r.remembered for r in results)
    mp = statistics.median(prices) if prices else 0.0
    mr = statistics.median(research) if research else 0.0
    return [
        Target(
            "M62.T1.price",
            mp >= DIVERGE_PRICE,
            f"median price gap {mp:.0%} over {len(prices)} pairs (>= {DIVERGE_PRICE:.0%})",
        ),
        Target(
            "M62.T1.research",
            mr >= DIVERGE_RESEARCH,
            f"median research-share gap {mr:.0%} (>= {DIVERGE_RESEARCH:.0%})",
        ),
        Target(
            "M62.T2",
            wars >= BITE_SEEDS,
            f"a price war within 12 months on {wars} of {len(results)} seeds (>= {BITE_SEEDS})",
        ),
        Target(
            "M62.T3",
            kept >= MEMORY_SEEDS,
            f"below neutral 3 years after a hostile bid on {kept} of {len(results)} seeds "
            f"(>= {MEMORY_SEEDS})",
        ),
        Target(
            "M62.T4",
            FAIR[0] <= avg <= FAIR[1] and weak < avg,
            f"guess right {avg:.0%} with average analysts, {weak:.0%} with weak, over "
            f"{guesses} readings ({FAIR[0]:.0%}-{FAIR[1]:.0%}, weak lower)",
        ),
    ]
