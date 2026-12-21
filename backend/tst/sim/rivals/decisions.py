"""Rival decisions (docs/formulas.md 15.2-15.3): one action a month in phase 2, the effects
that run for a few months, segment-share memory, and the month's market news.

Randomness: stream `rivals`, key `(company_id,)`; one normal draw per candidate action in the
order they are listed (products by id, segments in categories.yaml order, actions in
RIVAL_ACTIONS order). Every decision is a `RivalMove`; the repository logs it to decision_log
with source "rival" and replay recomputes it (ADR-0015 section 5).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from fractions import Fraction

import numpy as np
from simcore.kernel.money import exact, times

from tst.sim.data_models import RIVAL_ACTIONS, SCORE_MAX, Balance, GameData
from tst.sim.geo import formulas as gf
from tst.sim.geo.cities import home_region
from tst.sim.geo.models import ProductRegion, RegionalSegment
from tst.sim.ledger import CASH, LedgerBalances, LedgerEntry, account_balance
from tst.sim.log import LogItem, inbox_item
from tst.sim.mna.style import style  # M14 (28.5): a kept brand's directive
from tst.sim.people.models import current_ability
from tst.sim.products import formulas as pf
from tst.sim.products.models import SELLING, Product, ProductSegment
from tst.sim.research.levels import tech_factor
from tst.sim.research.rivals import RESEARCH, research_needs, researching, start_research
from tst.sim.rivals import formulas as f
from tst.sim.rivals.characters import rivalry_mult
from tst.sim.rivals.models import PoachApproach, RivalEffect, RivalMove, SegmentShare, stream_key
from tst.sim.rivals.poaching import TARGET_KEY, poach_draw
from tst.sim.rivals.startups import startup_funding
from tst.sim.rivals.strategy.archetypes import action_weight, levers
from tst.sim.rivals.strategy.ledger import in_war
from tst.sim.rng import RngFactory
from tst.sim.state import (
    CompanyState,
    GameState,
    derived,
    from_all,
    from_inputs,
    player_companies,
    with_approach,
    with_pool,
    with_product,
    with_product_region,
    with_product_segment,
    with_regional_segment,
    with_rival_effect,
    with_rival_move,
    with_segment_shares,
)

PUSHES = ("feature_push", "quality_push", "brand_push")
PERCENT = 100  # tunable-exempt: percent in news words


@dataclass(frozen=True, slots=True)
class Candidate:
    action: str
    need: float
    product_id: int | None = None
    segment: str | None = None  # for enter_region (M9): the region's key


ENTER_REGION = "enter_region"  # M9 (19.6): weighted as enter_segment


def selling_regions(state: GameState, product: Product, home: str) -> set[str]:
    """Regions a product sells or is launching in: home if it has home segments."""
    regions = {r.region for r in state.regions_of(product.id)}
    if state.segments_of(product.id):
        regions.add(home)
    return regions


def region_unserved(
    state: GameState, category: str, segments: Iterable[str], region: str, home: str
) -> float:
    """Unserved share of a region's demand in the given segments of a category (19.6)."""
    demand = served = 0.0
    for seg in segments:
        if region == home:
            market = state.market(category, seg)
            demand += market.addressable if market is not None else 0.0
            served += _served_home(state, category, seg)
        else:
            rmarket = state.regional_market(category, seg, region)
            demand += rmarket.addressable if rmarket is not None else 0.0
            served += _served_abroad(state, category, seg, region)
    return max(0.0, demand - served) / demand if demand > 0 else 0.0


def _served_home(state: GameState, category: str, segment: str) -> float:
    """sum(customers) of `_rivals_in(state, category, segment)`, for every key at once per state
    (M60: each rival's candidates summed them again; the same values in the same order)."""

    def index() -> dict[tuple[str, str], float]:
        return {k: sum(s.customers for _, s in v) for k, v in _live_priced_index(state).items()}

    return derived(state, "served_home", index).get((category, segment), 0)


def _served_abroad(state: GameState, category: str, segment: str, region: str) -> float:
    """The customers of live products of `category` in `region`'s `segment`, summed over the
    state's regional segments in their order (19.6). M60: kept per key while the regional
    segments and products are the same tuples (a rival's move replaces the state, rarely
    these), the segments grouped by region and segment once per tuple; the same values summed
    in the same order."""
    segments = state.regional_segments

    def grouped() -> dict[tuple[str, str], tuple[RegionalSegment, ...]]:
        out: dict[tuple[str, str], list[RegionalSegment]] = {}
        for r in segments:
            out.setdefault((r.region, r.segment), []).append(r)
        return {k: tuple(v) for k, v in out.items()}

    def totals() -> dict[tuple[str, str, str], float]:
        # M62: every key at once per tuple pair (a price reaction replaces the segments, and
        # each key was summed again); each key's terms in the same order, summed by `sum`
        terms: dict[tuple[str, str, str], list[float]] = {}
        for (r_region, r_segment), rows in from_inputs(
            segments, "regional_segments_by_region", grouped
        ).items():
            for r in rows:
                p = state.product(r.product_id)
                if p is not None and p.status == "live":
                    terms.setdefault((p.category, r_segment, r_region), []).append(r.customers)
        return {k: sum(v) for k, v in terms.items()}

    return from_all((segments, state.products), "served_abroad", totals).get(
        (category, segment, region), 0
    )


def region_candidates(
    state: GameState, company: CompanyState, months: float, balance: Balance, data: GameData
) -> list[Candidate]:
    """enter_region for each live product and region it does not sell in yet, in regions.yaml
    order: need (unserved share - 0.4) / 0.4 with 12 months of costs in cash (19.6)."""
    if not data.region_markets or not data.cities:
        return []
    entry = balance.geo.region_entry
    home = home_region(state, balance, data)
    out: list[Candidate] = []
    for product in sorted(state.company_products(company.id), key=lambda p: p.id):
        if product.status != "live":
            continue
        selling = selling_regions(state, product, home)
        segments = product_segment_keys(state, product, data)
        for region in data.region_keys:
            if region in selling:
                continue
            need = 0.0
            # M38 (49.5): a car maker stays out where a vehicles tariff on its cars bites
            from tst.sim.vehicles.rivals import blocked_region

            if months >= entry.cash_months and not blocked_region(
                state, company, region, balance, data
            ):
                unserved = region_unserved(state, product.category, segments, region, home)
                need = max(0.0, min(1.0, (unserved - entry.unserved) / entry.span))
            out.append(Candidate(ENTER_REGION, need, product.id, region))
    return out


def product_segment_keys(state: GameState, product: Product, data: GameData) -> list[str]:
    """Segments the product sells anywhere, in categories.yaml order."""
    keys = {s.segment for s in state.segments_of(product.id)}
    keys |= {r.segment for r in state.regional_segments_of(product.id)}
    return [k for k in data.category(product.category).segment_keys if k in keys]


# --- Memory: shares of served customers (phase 11) -------------------------------------------


def served_shares(state: GameState) -> dict[tuple[int, str], float]:
    """Each selling product's share of its segment's served customers now."""
    totals: dict[tuple[str, str], float] = {}
    rows: list[tuple[Product, ProductSegment]] = []
    for product in state.products:
        if product.status not in SELLING:
            continue
        for seg in state.segments_of(product.id):
            totals[(product.category, seg.segment)] = (
                totals.get((product.category, seg.segment), 0.0) + seg.customers
            )
            rows.append((product, seg))
    out = {}
    for product, seg in rows:
        total = totals[(product.category, seg.segment)]
        out[(product.id, seg.segment)] = seg.customers / total if total > 0 else 0.0
    return out


def remember_shares(state: GameState, balance: Balance) -> GameState:
    """Append this month's share to each product-segment's history (window + 1 kept)."""
    keep = balance.rivals.window_turns + 1
    known = {(s.product_id, s.segment): s for s in state.segment_shares}
    shares = []
    for key, share in served_shares(state).items():
        old = known.get(key)
        history = (*(old.history if old else ()), share)[-keep:]
        shares.append(SegmentShare(key[0], key[1], history))
    return with_segment_shares(state, shares)  # M45: one state update for them all


def share_change(state: GameState, product_id: int, segment: str, window: int) -> float | None:
    """Share now minus share `window` months ago; None without that much history. From an
    index kept per shares tuple (M62: each rival scanned every row for every segment); the
    first row per product-segment, as the scan found it."""
    shares = state.segment_shares

    def index() -> dict[tuple[int, str], float | None]:
        out: dict[tuple[int, str], float | None] = {}
        for s in shares:
            key = (s.product_id, s.segment)
            if key not in out:
                out[key] = (
                    None if len(s.history) <= window else s.history[-1] - s.history[-1 - window]
                )
        return out

    return from_inputs(shares, ("share_change", window), index).get((product_id, segment))


# --- Costs and cash ---------------------------------------------------------------------------


def monthly_cost_cents(state: GameState, company_id: int, balance: Balance, data: GameData) -> int:
    from tst.sim.hiring.phases import monthly_costs  # phases import this module's callers

    return sum(amount for _, _, amount in monthly_costs(state, company_id, balance, data))


def cash_months(
    state: GameState, company_id: int, balances: LedgerBalances, balance: Balance, data: GameData
) -> float:
    cost = monthly_cost_cents(state, company_id, balance, data)
    cash = account_balance(balances, company_id, CASH)
    # money-exact: ratio: months of cash, compared with thresholds
    return float("inf") if cost <= 0 else cash / cost


# --- Candidate actions ------------------------------------------------------------------------


def _feature(product: Product, data: GameData, turn: int) -> float:
    if product.held_feature is not None:
        return product.held_feature
    return pf.feature_score(product.feature_points, data.category(product.category), turn)


def _appeal(product: Product, seg: ProductSegment, data: GameData, turn: int) -> float:
    if seg.price_cents is None:
        return 0.0
    reference = data.category(product.category).market(seg.segment).reference_price_cents
    return pf.appeal(
        data.segment(seg.segment).weights,
        product.quality,
        pf.price_score(reference, seg.price_cents),
        product.brand,
        _feature(product, data, turn),
    )


def _rivals_in(
    state: GameState, category: str, segment: str
) -> tuple[tuple[Product, ProductSegment], ...]:
    """Live products priced in the category's segment, in the state's product order, from an
    index built once per state (M45: each rival's candidates scanned every product)."""

    return _live_priced_index(state).get((category, segment), ())


def _live_priced(
    state: GameState,
) -> Callable[[], dict[tuple[str, str], tuple[tuple[Product, ProductSegment], ...]]]:
    def index() -> dict[tuple[str, str], tuple[tuple[Product, ProductSegment], ...]]:
        out: dict[tuple[str, str], list[tuple[Product, ProductSegment]]] = {}
        for product in state.products:
            if product.status != "live":
                continue
            for seg in state.segments_of(product.id):
                if seg.price_cents is not None:
                    out.setdefault((product.category, seg.segment), []).append((product, seg))
        return {k: tuple(v) for k, v in out.items()}

    return index


def _live_priced_index(
    state: GameState,
) -> dict[tuple[str, str], tuple[tuple[Product, ProductSegment], ...]]:
    """`_live_priced` kept while the products and their segments are the same tuples (M62: a
    rival's reaction replaces the state, often neither); the same rows in the same order."""
    return from_all(
        (state.products, state.product_segments), "live_priced_by_segment", _live_priced(state)
    )


def player_target(
    state: GameState, balance: Balance, data: GameData, u: float | None = None
) -> int | None:
    """A player's employee in the top 30% by true CA, not the founder and not already
    approached (15.6). With a draw `u` in [0, 1) the target is drawn among them weighted by
    CA, a seat holder's weight x `seat_holder_weight` (M10d, product manager 2026-11-02);
    without one, the first eligible by CA (ties by id), which says whether anyone is free."""
    player = state.player.id
    pending = {a.person_id for a in state.approaches if a.status == "pending"}
    staff = [
        e
        for e in state.staff(player)
        if e.status == "active" and not state.person(e.person_id).is_founder
    ]
    if not staff:
        return None
    ranked = sorted(
        staff,
        key=lambda e: (-current_ability(state.person(e.person_id), data), e.person_id),
    )
    top = max(1, int(len(ranked) * balance.rivals.poach.top_fraction))
    free = [e for e in ranked[:top] if e.person_id not in pending]
    if not free:
        return None
    if u is None:
        return free[0].person_id
    seated = {s.person_id for s in state.exec_seats if s.company_id == player and s.person_id}
    weight = balance.rivals.poach.seat_holder_weight
    weights = [
        current_ability(state.person(e.person_id), data) * (weight if e.person_id in seated else 1)
        for e in free
    ]
    total = sum(weights)
    if total <= 0:
        return free[0].person_id
    point, run = u * total, 0.0
    for e, w in zip(free, weights, strict=True):
        run += w
        if point < run:
            return e.person_id
    return free[-1].person_id


def candidates(
    state: GameState,
    company: CompanyState,
    balances: LedgerBalances,
    balance: Balance,
    data: GameData,
) -> list[Candidate]:
    rv = balance.rivals
    need = rv.need
    turn = state.turn
    out: list[Candidate] = []
    months = cash_months(state, company.id, balances, balance, data)
    player = state.player.id
    player_products = [p for p in state.company_products(player) if p.status == "live"]
    arch = levers(state, company, balance, data)  # M62 (67.2): prices steer toward its target
    target: list[int | None] = []  # player_target, found at most once a call
    for product in sorted(state.company_products(company.id), key=lambda p: p.id):
        if product.status != "live":
            continue
        category = data.category(product.category)
        own = {s.segment: s for s in state.segments_of(product.id)}
        if not own and state.regions_of(product.id):
            continue  # sells only abroad: it comes home through enter_region (M9, 19.6)
        for seg_key in category.segment_keys:
            seg = own.get(seg_key)
            if seg is None or seg.price_cents is None:
                market = state.market(product.category, seg_key)
                served = _served_home(state, product.category, seg_key)
                unserved = 0.0
                if market is not None and market.addressable > 0:
                    unserved = max(0.0, market.addressable - served) / market.addressable
                out.append(
                    Candidate(
                        "enter_segment", f.need_enter(unserved, months, need), product.id, seg_key
                    )
                )
                continue
            change = share_change(state, product.id, seg_key, rv.window_turns) or 0.0
            others = [
                (p, s)
                for p, s in _rivals_in(state, product.category, seg_key)
                if p.id != product.id
            ]
            mine = _appeal(product, seg, data, turn)
            next_best = max((_appeal(p, s, data, turn) for p, s in others), default=0.0)
            best_feature = max((_feature(p, data, turn) for p, _ in others), default=0.0)
            best_quality = max((p.quality for p, _ in others), default=0.0)
            best_brand = max((p.brand for p, _ in others), default=0.0)
            cut = f.need_price_cut(-change, need)
            rise = f.need_price_rise(mine - next_best, change < 0, need)
            if arch is not None:  # M62 (67.2)
                reference = category.market(seg_key).reference_price_cents
                cut, rise = reposition(
                    cut,
                    rise,
                    # money-exact: ratio: price over the archetype's target price
                    seg.price_cents / (reference * arch.price_factor),
                    in_war(state, product.id, seg_key),
                    balance,
                )
            elif in_war(state, product.id, seg_key):  # M71: a scripted war (tutorial ch. 3)
                rise = 0.0  # 67.4: no rise during a price war, for a rival without an archetype
            out += [
                Candidate("price_cut", cut, product.id, seg_key),
                Candidate("price_rise", rise, product.id, seg_key),
                Candidate(
                    "feature_push",
                    f.need_gap(best_feature, _feature(product, data, turn), need.feature_gap),
                    product.id,
                    seg_key,
                ),
                Candidate(
                    "quality_push",
                    f.need_gap(best_quality, product.quality, need.quality_gap),
                    product.id,
                    seg_key,
                ),
                Candidate(
                    "brand_push",
                    f.need_gap(best_brand, product.brand, need.brand_gap),
                    product.id,
                    seg_key,
                ),
            ]
            gain = max(
                (
                    share_change(state, p.id, seg_key, rv.window_turns) or 0.0
                    for p in player_products
                    if p.category == product.category
                    and any(s.segment == seg_key for s in state.segments_of(p.id))
                ),
                default=0.0,
            )
            if gain > 0 and not target:  # the state is the same for every segment: once
                target.append(player_target(state, balance, data))
            has_target = gain > 0 and target[0] is not None
            out.append(
                Candidate("poach", f.need_poach(gain, has_target, need), product.id, seg_key)
            )
    out.append(Candidate("cut_costs", f.need_cut_costs(months, need)))
    order = {a: i for i, a in enumerate(RIVAL_ACTIONS)}
    ranked = sorted(out, key=lambda c: (c.product_id or 0, c.segment or "", order[c.action]))
    # Region entry (M9, 19.6) comes after v1's candidates, so their draws are unchanged;
    # research (M11, 21.6) after those, one candidate per domain, its domain in `segment`.
    # M62 (67.1): below 1, the research lever also scales the need (a lead gap matters less
    # to a strategy that does not compete on technology)
    damp = 1.0 if arch is None else min(1.0, arch.research)
    research = [
        Candidate(RESEARCH, n.need * damp, None, n.domain)
        for n in research_needs(state, company, balance, data)
    ]
    return ranked + region_candidates(state, company, months, balance, data) + research


def reposition(
    cut: float, rise: float, ratio: float, at_war: bool, balance: Balance
) -> tuple[float, float]:
    """67.2: the price cut and rise needs raised toward the archetype's target price, `ratio`
    = price / (p_ref x price_factor); no rise during a price war (67.4)."""
    rp = balance.strategy.reposition
    cut = max(cut, f.clamp01((ratio - 1 - rp.band) / rp.span))
    rise = max(rise, f.clamp01((1 - rp.band - ratio) / rp.span))
    return cut, 0.0 if at_war else rise


def _moves_of(state: GameState, company_id: int) -> tuple[RivalMove, ...]:
    """A rival's moves in the state, in the state's order, from an index built once per state
    (M37: scanning every rival's moves for every candidate grew with the dynasty years'
    entrants; the same moves, so the same answers)."""

    moves = state.rival_moves
    return derived(state, "rival_moves_by_company", lambda: _moves_index(moves)).get(company_id, ())


# M62: the last moves tuple indexed and its index. A month's rivals each add a move, so each
# new state's moves are the last ones plus a few: those are added to a copy of the last index
# in place of a scan of every move (the same tuples in the same order). One atomic slot.
_LAST_MOVES: tuple[tuple[RivalMove, ...], dict[int, tuple[RivalMove, ...]]] = ((), {})


def _moves_index(moves: tuple[RivalMove, ...]) -> dict[int, tuple[RivalMove, ...]]:
    global _LAST_MOVES
    last, index = _LAST_MOVES
    n = len(last)
    if n and len(moves) >= n and moves[:n] == last:
        out = dict(index)
        for m in moves[n:]:
            out[m.company_id] = (*out.get(m.company_id, ()), m)
    else:
        grouped: dict[int, list[RivalMove]] = {}
        for m in moves:
            grouped.setdefault(m.company_id, []).append(m)
        out = {k: tuple(v) for k, v in grouped.items()}
    _LAST_MOVES = (moves, out)
    return out


def _cooling(state: GameState, company_id: int, c: Candidate, balance: Balance) -> bool:
    rv = balance.rivals
    since = state.turn - rv.cooldown_turns
    if c.action == RESEARCH:  # M11 (21.6): one research action at a time
        return researching(state, company_id)
    mine = _moves_of(state, company_id)
    if c.action == ENTER_REGION:  # M9: one region entry per rival per its cooldown (19.6)
        after = state.turn - balance.geo.region_entry.cooldown_turns
        return any(m.action == ENTER_REGION and m.turn > after for m in mine)
    for m in mine:
        if (
            m.action == c.action
            and m.product_id == c.product_id
            and m.segment == c.segment
            and m.turn > since
        ):
            return True
    if c.action in PUSHES:
        return (company_id, c.action, c.product_id) in _active_effects(state)
    if c.action == "cut_costs":
        return (company_id, "cut_costs", None) in _active_effects(state)
    return False


def _active_effects(state: GameState) -> frozenset[tuple[int, str, int | None]]:
    """The (company, kind, product) of every effect still running this month, and (company,
    "cut_costs", None) for each company cutting costs (M62: each push candidate scanned every
    effect; kept while the effects tuple and the month are the same, the same answers)."""
    effects, turn = state.rival_effects, state.turn

    def index() -> frozenset[tuple[int, str, int | None]]:
        out: set[tuple[int, str, int | None]] = set()
        for e in effects:
            if e.end_turn >= turn:
                out.add((e.company_id, e.kind, e.product_id))
                if e.kind == "cut_costs":
                    out.add((e.company_id, "cut_costs", None))
        return frozenset(out)

    return from_inputs(effects, ("rival_active_effects", turn), index)


def choose(
    state: GameState,
    company: CompanyState,
    gen: np.random.Generator,
    balances: LedgerBalances,
    balance: Balance,
    data: GameData,
) -> tuple[Candidate, float] | None:
    """The best action by utility, if at least act_threshold (15.3)."""
    rv = balance.rivals
    weights = rv.weights[style(state, company)]
    best: tuple[Candidate, float] | None = None
    # M14b (29.4): a rival in a rivalry weights actions against the player's products (and
    # poaching from the player) x feud.target_mult.
    mult = rivalry_mult(state, company.id, balance)
    against = _player_markets(state) if mult != 1 else frozenset()
    arch = levers(state, company, balance, data)  # M62 (67.1): the archetype's weights
    for c in candidates(state, company, balances, balance, data):
        noise = float(gen.normal(0.0, rv.noise_sd))
        if c.need <= 0 or _cooling(state, company.id, c, balance):
            continue
        weight = (
            balance.rnd.rival.weights.get(style(state, company), 1.0)
            if c.action == RESEARCH  # M11 (21.6)
            else weights.get(c.action, weights["enter_segment"])
        )
        if arch is not None:
            weight *= arch.research if c.action == RESEARCH else action_weight(arch, c.action)
        if mult != 1 and _against_player(state, c, against):
            weight *= mult
        u = f.utility(c.need, weight, noise)
        if best is None or u > best[1]:
            best = (c, u)
    if best is None or best[1] < rv.act_threshold:
        return None
    return best


def _player_markets(state: GameState) -> frozenset[tuple[str, str]]:
    """(category, segment) where a player product is live (M14b, 29.4)."""
    return frozenset(
        (p.category, seg.segment)
        for c in player_companies(state)
        for p in state.company_products(c.id)
        if p.status in ("live", "sunset")
        for seg in state.segments_of(p.id)
    )


def _against_player(state: GameState, c: Candidate, markets: frozenset[tuple[str, str]]) -> bool:
    if c.action == "poach":
        return True
    product = state.product(c.product_id) if c.product_id is not None else None
    return product is not None and (product.category, c.segment) in markets


# --- Effects of an action (15.3) --------------------------------------------------------------


def _effect(
    state: GameState, company_id: int, kind: str, product_id: int | None, balance: Balance
) -> GameState:
    effect_id, ids = state.next_ids.take("rival_effect")
    effect = RivalEffect(
        id=effect_id,
        company_id=company_id,
        kind=kind,  # type: ignore[arg-type]
        start_turn=state.turn,
        end_turn=state.turn + balance.rivals.push_turns - 1,
        product_id=product_id,
    )
    return with_rival_effect(state.evolve(next_ids=ids), effect)


def _grow_builders(state: GameState, company_id: int, fraction: float) -> GameState:
    for pool in state.company_pools(company_id):
        if pool.function == "builder":
            state = with_pool(state, replace(pool, headcount=pool.headcount * (1 + fraction)))
    return state


def segment_label(data: GameData, segment: str | None) -> str:
    return data.segment(segment).label if segment else ""


def act(
    state: GameState,
    company: CompanyState,
    c: Candidate,
    balance: Balance,
    data: GameData,
    rng: RngFactory | None = None,
) -> tuple[GameState, str]:
    """Apply the chosen action; returns the news words."""
    rv = balance.rivals
    arch = levers(state, company, balance, data)  # M62 (67.1): price factor and capex share
    product = state.product(c.product_id) if c.product_id is not None else None
    seg_label = segment_label(data, c.segment) if c.action not in (ENTER_REGION, RESEARCH) else ""
    if c.action in ("price_cut", "price_rise") and product is not None:
        seg = next(s for s in state.segments_of(product.id) if s.segment == c.segment)
        factor = rv.price_cut if c.action == "price_cut" else rv.price_rise
        state = with_product_segment(
            state, replace(seg, price_cents=max(1, times(seg.price_cents or 0, factor)))
        )
        pct = round(abs(1 - factor) * PERCENT)
        verb = "cut" if c.action == "price_cut" else "raised"
        return state, f"{verb} {seg_label} prices {pct}% on {product.name}"
    if c.action in ("feature_push", "quality_push") and product is not None:
        state = _effect(state, company.id, c.action, product.id, balance)
        lever = arch.capex if arch is not None else 1.0  # money-exact: ratio (a lever)
        # money-exact: ratio: the builder pool's growth share x the archetype's lever
        growth = rv.push_pool_growth * lever
        state = _grow_builders(state, company.id, growth)
        what = "feature" if c.action == "feature_push" else "quality"
        return state, f"started a {what} push on {product.name}"
    if c.action == "brand_push" and product is not None:
        state = _effect(state, company.id, c.action, product.id, balance)
        budget = round(product.marketing_budget_cents * (1 + exact(rv.brand_push_marketing)))
        state = with_product(state, replace(product, marketing_budget_cents=budget))
        return state, f"started a brand push on {product.name}"
    if c.action == "enter_segment" and product is not None and c.segment is not None:
        market = data.category(product.category).market(c.segment)
        factor = arch.price_factor if arch is not None else rv.price_factor[style(state, company)]
        price = times(market.reference_price_cents, factor)
        state = with_product_segment(
            state,
            ProductSegment(
                product_id=product.id, segment=c.segment, price_cents=price, added_turn=state.turn
            ),
        )
        return state, f"entered {seg_label} with {product.name}"
    if c.action == RESEARCH and c.segment is not None:  # M11 (21.6)
        return start_research(state, company, c.segment, balance, data)
    if c.action == ENTER_REGION and product is not None and c.segment is not None:
        return enter_region(state, company, product, c.segment, balance, data)
    if c.action == "cut_costs":
        for pool in state.company_pools(company.id):
            # money-exact: ratio: a headcount cut, not money
            headcount = pool.headcount * (1 - rv.cut_costs_pools)
            state = with_pool(state, replace(pool, headcount=headcount))
        for p in state.company_products(company.id):
            budget = round(p.marketing_budget_cents * (1 - exact(rv.cut_costs_marketing)))
            state = with_product(state, replace(p, marketing_budget_cents=budget))
        state = _effect(state, company.id, "cut_costs", None, balance)
        return state, "cut costs"
    if c.action == "poach":
        if company.parent_id is not None:  # M14 (28.5): a kept brand never poaches its parent
            return state, ""
        u = None
        if rng is not None:  # keyed by the rival's identity (M10d; ADR-0013 amendment)
            u = poach_draw(rng, state.turn, *stream_key(company.id, company.rival_key), TARGET_KEY)
        target = player_target(state, balance, data, u)
        if target is None:
            return state, ""
        state = approach(state, company, target, balance, data)
        return state, "approached one of your people"
    return state, ""


def enter_region(
    state: GameState,
    company: CompanyState,
    product: Product,
    region: str,
    balance: Balance,
    data: GameData,
    *,
    news: bool = True,
) -> tuple[GameState, str]:
    """A rival starts selling a product in a region at once, in every segment it sells
    anywhere, at p_ref x price index x its personality's price factor (19.6). Rivals have
    no offices and do not localize (M9 brief)."""
    home = home_region(state, balance, data)
    arch = levers(state, company, balance, data)  # M62 (67.1)
    factor = (
        arch.price_factor
        if arch is not None
        else balance.rivals.price_factor[style(state, company)]
    )
    category = data.category(product.category)
    for seg in product_segment_keys(state, product, data):
        reference = category.market(seg).reference_price_cents
        if region == home:
            price = max(1, times(reference, factor))
            if state.product_segment(product.id, seg) is None:
                state = with_product_segment(
                    state, ProductSegment(product.id, seg, price, added_turn=state.turn)
                )
            continue
        price = gf.regional_price_cents(
            reference, region, home, data, factor, category=product.category
        )  # M10r; M53: a category's own index
        state = with_regional_segment(
            state, RegionalSegment(product.id, region, seg, price, added_turn=state.turn)
        )
    if region != home:
        state = with_product_region(
            state, ProductRegion(product.id, region, state.turn, state.turn)
        )
    return state, f"entered {data.region(region).label} with {product.name}" if news else ""


def approach(
    state: GameState, company: CompanyState, person_id: int, balance: Balance, data: GameData
) -> GameState:
    """A poach approach (15.6): above the person's current pay by `pay_premium` x the rival's
    poach appetite (67.4), and at least offer_mult x the role and level's market rate (M71r-A,
    playtest 7 bug 5: an offer at the market rate sat below a well-paid person's salary)."""
    from tst.sim.hiring.formulas import market_mid_cents
    from tst.sim.rivals.strategy.archetypes import poach_appetite

    employment = state.employment_of(person_id)
    assert employment is not None
    from tst.sim.geo.cities import work_multiplier_bp

    market = market_mid_cents(
        data.role(employment.role).salary_band_mid_cents[employment.level],
        work_multiplier_bp(state, employment, balance, data),
    )
    pb = balance.rivals.poach
    appetite = poach_appetite(state, company, balance, data)
    # money-exact: ratio (the premium on pay is a rate; times() rounds once)
    above = times(employment.salary_cents, 1 + pb.pay_premium * appetite)
    offer = max(times(market, pb.offer_mult), above)
    approach_id, ids = state.next_ids.take("approach")
    return with_approach(
        state.evolve(next_ids=ids),
        PoachApproach(
            id=approach_id,
            rival_id=company.id,
            person_id=person_id,
            offer_cents=offer,
            made_turn=state.turn,
        ),
    )


def approach_note(state: GameState, made: PoachApproach) -> LogItem:
    """The player's inbox item for a rival's approach (15.6)."""
    person = state.person(made.person_id)
    employment = state.employment_of(person.id)
    return inbox_item(
        state.turn,
        state.player.id,
        "rival_approach",
        link_kind="person",
        link_id=person.id,
        rival=state.company(made.rival_id).name,
        name=f"{person.first_name} {person.last_name}",
        offer_cents=made.offer_cents,
        salary_cents=employment.salary_cents if employment else 0,
    )


# --- Phase 2 ----------------------------------------------------------------------------------


def held(state: GameState, company: CompanyState, balance: Balance, data: GameData) -> bool:
    """A rival its own system holds to history this month: it makes no 15.3 decision (cars
    49.1, robots 53.1, drugs 55.5, space 56, telecom 62.4, finance 64.5, media 65.7)."""
    from tst.sim.finserv.rivals import holds as finance_holds
    from tst.sim.media.rivals import holds as media_holds
    from tst.sim.pharma.rivals import holds as pharma_holds
    from tst.sim.robotics.rivals import holds as robot_holds
    from tst.sim.space.rivals import holds as space_holds
    from tst.sim.telecom.rivals import holds as telecom_holds
    from tst.sim.vehicles.rivals import holds

    return (
        holds(state, company, balance, data)
        or robot_holds(state, company, balance, data)
        or pharma_holds(state, company, balance, data)
        or space_holds(state, company, balance, data)
        or telecom_holds(state, company, balance, data)
        or finance_holds(state, company, balance, data)
        or media_holds(state, company, balance, data)
    )


def _decide(
    state: GameState,
    company: CompanyState,
    c: Candidate,
    rng: RngFactory,
    balance: Balance,
    data: GameData,
    moves: list[RivalMove],
    logs: list[LogItem],
) -> GameState:
    """Apply the month's chosen action and record its move (15.3); a poaching approach is a
    relation event (M62, 67.5)."""
    state, words = act(state, company, c, balance, data, rng)
    if not words:
        return state
    move_id, ids = state.next_ids.take("rival_move")
    move = RivalMove(
        id=move_id,
        company_id=company.id,
        turn=state.turn,
        action=c.action,
        product_id=c.product_id,
        segment=c.segment,
        detail=f"{company.name} {words}",
    )
    state = with_rival_move(state.evolve(next_ids=ids), move)
    moves.append(move)
    if c.action == "poach":
        made = max(state.approaches, key=lambda a: a.id)
        logs.append(approach_note(state, made))
        # M67r-B (review 11 item 1): the "poaching" relation event is recorded when the
        # player learns of the approach (approaches.decide_told, or on leaving), never before
    return state


def rival_month(
    state: GameState,
    rng: RngFactory,
    balances: LedgerBalances,
    balance: Balance,
    data: GameData,
) -> tuple[GameState, tuple[RivalMove, ...], tuple[LogItem, ...], tuple[LedgerEntry, ...]]:
    """Each rival still in business decides once, by company id (15.3); a startup short of
    cash tries to raise first, and cuts costs if that fails (15.4)."""
    moves: list[RivalMove] = []
    logs: list[LogItem] = []
    entries: list[LedgerEntry] = []
    for company in state.rivals():
        if company.personality is None:
            continue
        if held(state, company, balance, data):
            continue
        gen = rng.stream(state.turn, "rivals", *stream_key(company.id, company.rival_key))
        chosen = choose(state, company, gen, balances, balance, data)
        if company.is_startup:
            from tst.sim.mna.deals import open_deal

            months = cash_months(state, company.id, balances, balance, data)
            cost = monthly_cost_cents(state, company.id, balance, data)
            u = float(gen.random())  # drawn either way, so the month's later draws stay put
            # M71r-A (review 12 A02a): a startup under an agreed sale raises no round
            if open_deal(state, company.id) is not None:
                months = float("inf")
            state, raised, funded, failed = startup_funding(
                state, company, u, months, cost, balance, data
            )
            entries += raised
            if funded is not None:
                moves.append(funded)
            if failed:
                chosen = (Candidate("cut_costs", 1.0), 1.0)
            company = state.company(company.id)
        if chosen is not None:
            state = _decide(state, company, chosen[0], rng, balance, data, moves, logs)
        arch = levers(state, company, balance, data)  # M62 (67.4): the month's reactions
        if arch is not None:
            from tst.sim.rivals.strategy.reactions import react

            state, reacted, fees = react(
                state, state.company(company.id), arch, rng, balances, balance, data
            )
            moves += reacted
            entries += fees  # M67r-A: a failed tender's fee
    return state, tuple(moves), tuple(logs), tuple(entries)


def apply_effects(state: GameState, balance: Balance, data: GameData) -> GameState:
    """Phase 3: running pushes, cost-cut drag and departed builders change rival products
    (15.2); finished brand pushes return their extra marketing."""
    rv = balance.rivals
    turn = state.turn
    for e in state.rival_effects:
        if e.start_turn > turn:
            continue
        if e.end_turn < turn:
            continue
        targets = (
            [state.product(e.product_id)]
            if e.product_id is not None and state.product(e.product_id) is not None
            else [p for p in state.company_products(e.company_id)]
        )
        company = state.company(e.company_id)
        for product in targets:
            if product is None or product.status == "retired":
                continue
            if e.kind == "feature_push":
                product = _add_feature(product, rv.feature_push_rate, data, turn)
            elif e.kind == "quality_push":
                target = rv.qcap_per_skill * (company.builder_skill or 0.0)
                # the rival's own lead and first-mover window (M11, 21.2)
                target = tech_factor(state, company.id, product.category, balance, data).cap(target)
                step = min(rv.quality_push_rate, max(0.0, target - product.quality))
                product = replace(product, quality=product.quality + step)
            elif e.kind == "brand_push":
                product = replace(product, brand=min(SCORE_MAX, product.brand + rv.brand_push_rate))
            elif e.kind == "cut_costs":
                product = _add_feature(product, -rv.cut_costs_drag, data, turn)
                product = replace(product, brand=max(0.0, product.brand - rv.cut_costs_drag))
            elif e.kind == "builder_left":
                hit = rv.poach.key_builder_quality_hit / rv.push_turns
                product = replace(product, quality=max(0.0, product.quality - hit))
            if e.kind == "brand_push" and e.end_turn == turn:
                product = replace(
                    product,
                    marketing_budget_cents=round(
                        Fraction(product.marketing_budget_cents)
                        / (1 + exact(rv.brand_push_marketing))
                    ),
                )
            state = with_product(state, product)
    return state


def _add_feature(product: Product, amount: float, data: GameData, turn: int) -> Product:
    """Feature score +amount: an incumbent's held score, or a developing product's F by the
    points that move its score that much this month (11.4)."""
    if product.held_feature is not None:
        held = max(0.0, min(SCORE_MAX, product.held_feature + amount))
        return replace(product, held_feature=held)
    # money-exact: ratio: `amount` is a feature-score change, not money
    points = amount / SCORE_MAX * pf.expected_features(data.category(product.category), turn)
    return replace(product, feature_points=max(0.0, product.feature_points + points))


def market_news(state: GameState, moves: tuple[RivalMove, ...]) -> tuple[LogItem, ...]:
    """One inbox item for the player listing the month's rival moves (15.5)."""
    if not moves:
        return ()
    lines = "; ".join(m.detail for m in moves)
    return (inbox_item(state.turn, state.player.id, "market_news", count=len(moves), lines=lines),)
