"""Product and market phases (docs/formulas.md section 11, ADR-0017).

Phase 3 develops products (quality and features), phase 5 runs every market segment
(appeal, churn, in play, choice, new customers, revenue), phase 6 adds hosting and
marketing to the monthly costs, phase 9 updates brand and grows demand, phase 10 applies
the ARR stage gates, and phase 11 writes each product's month-end history.

Incumbents' products are static (ADR-0017): they skip development and brand, and their
feature points follow F_exp so the feature score stays fixed. In the market they are
ordinary products, except that they use awareness 1 and no sales-capacity limit (11.7).
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from fractions import Fraction
from typing import TYPE_CHECKING

from simcore.kernel import dmath
from simcore.kernel.money import Cents, exact, exact_product, times

from tst.sim.calendar import MONTHS_PER_YEAR, turn_to_ym
from tst.sim.commodities import offtake
from tst.sim.data_models import SCORE_MAX, Balance, GameData, ProductsBalance
from tst.sim.facilities import cloud, compute
from tst.sim.facilities.compute import home_region_of
from tst.sim.finance import macro
from tst.sim.founder.effects import consumer_brand
from tst.sim.geo.formulas import cost_ratio
from tst.sim.geo.markets import ReachContext, reach_context
from tst.sim.geo.models import RegionalSegment
from tst.sim.geopolitics import sales as geo_sales
from tst.sim.hardware import cm_market, production
from tst.sim.ledger import CASH, COGS, REVENUE_SUBSCRIPTIONS, LedgerEntry, ledger_line
from tst.sim.log import LinkKind, LogItem, inbox_item
from tst.sim.markets import saturation
from tst.sim.medical import gate as medical_gate
from tst.sim.modes import challenges
from tst.sim.modes.models import world_start_turn
from tst.sim.modes.rankings import brand_bonus
from tst.sim.org.executives import CRO, side_factor
from tst.sim.org.pitch_execution import execution_factor
from tst.sim.org.rules import OrgView, org_view
from tst.sim.products import formulas as f
from tst.sim.products.estimates import shown_team
from tst.sim.products.models import SELLING, Product, ProductMonth, ProductSegment
from tst.sim.products.setup import regional_monthly_growth
from tst.sim.products.team import Team, product_team
from tst.sim.refining import phase as refining_phase
from tst.sim.research import eras
from tst.sim.research.levels import first_mover_appeal
from tst.sim.rng import RngFactory
from tst.sim.state import (
    GameState,
    reach_stage,
    with_all_markets,
    with_company,
    with_product,
    with_product_segment,
    with_regional_segment,
    with_segments,
    with_unit,
)
from tst.sim.world.cycles import growth_ratio as cycle_ratio

if TYPE_CHECKING:
    from tst.sim.platforms.phase import Effects

CONSUMER = "consumer"  # M24 (32.3): the consumer segment key (categories.yaml)

CUSTOMER_ROUNDING = 0.5  # tunable-exempt: customers are shown rounded; below this is "none"
PRODUCT_LINK: LinkKind = "product"

type FlowKey = tuple[int, str]  # (product_id, segment)


@dataclass(frozen=True, slots=True)
class Flow:
    """What phase 5 did for one product in one segment. `units`: units sold in a unit-sale
    market (M12b, 26.1), new customers x units per customer."""

    new: float = 0.0
    churned: float = 0.0
    revenue_cents: Cents = 0
    units: float = 0.0


def _views(state: GameState) -> dict[int, OrgView]:
    return {c.id: org_view(state, c.id) for c in state.ledger_companies()}


def team_of(
    state: GameState,
    view: OrgView,
    product: Product,
    balance: Balance,
    data: GameData,
    *,
    estimate: bool = False,
) -> Team:
    return product_team(
        state, view, product, data.category(product.category), balance, data, estimate=estimate
    )


def shown_turn(state: GameState) -> int:
    """The turn whose phase 3 last ran: displayed feature scores use its F_exp (11.14). In the
    world's first month nothing has run yet, so that month (M72, R12-16: not January 2010's, which
    a game begun before 2010 showed until 2010)."""
    return max(state.turn - 1, world_start_turn(state.mode))


def current_feature(product: Product, data: GameData, turn: int) -> float:
    return f.feature_score(product.feature_points, data.category(product.category), turn)


def reference_price(
    product: Product,
    segment: str,
    data: GameData,
    pricing_power: float = 1.0,
    price_index: float = 1.0,
) -> int:
    """The reference price a segment's price score uses: x the region's price index outside
    the home region (M9, 19.5), then x the CRO's pricing power in a sales-led segment (18.3).
    Sales, the current appeal and a price preview all use this one (M8r, Codex review 1
    finding 5)."""
    reference = data.category(product.category).market(segment).reference_price_cents
    if price_index != 1:
        reference = max(1, times(reference, price_index))
    if pricing_power != 1 and data.segment(segment).reach == "sales":
        reference = times(reference, pricing_power)
    return reference


def segment_appeal(
    product: Product,
    seg: ProductSegment | RegionalSegment,
    data: GameData,
    turn: int,
    pricing_power: float = 1.0,
    price_index: float = 1.0,
) -> float | None:
    """Appeal in one segment from the product's current scores; None without a price. In a
    sales-led segment the reference price is x `pricing_power`, the CRO's pricing power
    (18.3); 1 for v1 companies and rivals. `price_index`: a region's (19.5)."""
    return price_appeal(
        product, seg.segment, seg.price_cents, data, turn, pricing_power, price_index
    )


def price_appeal(
    product: Product,
    segment: str,
    price_cents: int | None,
    data: GameData,
    turn: int,
    pricing_power: float = 1.0,
    price_index: float = 1.0,
    feature_bonus: float = 0.0,
) -> float | None:
    """Appeal at a price in a segment (11.6); None without a price. `feature_bonus`: feature
    points from the product's platform and standards (M31, 44.3, 44.7), 0 before 2026."""
    if price_cents is None:
        return None
    reference = reference_price(product, segment, data, pricing_power, price_index)
    return f.appeal(
        data.segment(segment).weights,
        product.quality,
        f.price_score(reference, price_cents),
        product.brand,
        current_feature(product, data, turn) + feature_bonus,
    )


def pricing_power(
    state: GameState, product: Product, balance: Balance, *, estimate: bool = False
) -> float:
    """The CRO's pricing power for the product's company (18.3); 1 before stage 3.
    `estimate`: from the displayed ranges, for the API (M8r)."""
    return side_factor(state, product.company_id, CRO, "pricing", balance, estimate=estimate)


# --- Phase 3: development -------------------------------------------------------------------


def develop(
    state: GameState, rng: RngFactory, balance: Balance, data: GameData
) -> tuple[GameState, tuple[LogItem, ...]]:
    """Quality and features for every product that is not retired, by product id (11.4)."""
    pb = balance.products
    turn = state.turn
    views = _views(state)
    logs: list[LogItem] = []
    for product in state.products:
        if product.status == "retired":
            continue
        category = data.category(product.category)
        if product.is_static:
            assert product.held_feature is not None
            points = f.held_feature_points(product.held_feature, category, turn)
            state = with_product(state, replace(product, feature_points=points))
            continue
        team = team_of(state, views[product.company_id], product, balance, data)
        output = team.base_output(balance)
        if team.builders:
            sd = f.dev_noise_sd(team.mavericks, pb)
            noise = max(0.0, 1 + float(rng.stream(turn, "product_dev", product.id).normal(0, sd)))
            output *= noise
        quality = f.next_quality(product.quality, output, category.scope, team.qcap(balance), pb)
        rotting = f.is_rotting(output, category.scope, pb)
        if rotting and not product.rotting:  # numbers as the player can judge them (23.4)
            shown = shown_team(state, product.company_id, team, category, balance)
            logs.append(
                _slipping(turn, product, shown, shown.base_output(balance), category.scope, pb)
            )
        gained = output * team.gain_mult  # CPO (18.3), tech factor (21.2)
        if state.open_sources:  # M31 (44.6): an open product's community
            from tst.sim.platforms.opensource import feature_mult

            gained *= feature_mult(state, product.id, balance)
        if localizing(state, product.id):  # 10% slower while localizing (M9, 19.5)
            gained *= 1 - balance.markets.localize_slowdown
        updated = replace(
            product,
            quality=quality,
            feature_points=product.feature_points + gained,
            rotting=rotting,
        )
        state = with_product(state, updated)
    return state, tuple(logs)


def localizing(state: GameState, product_id: int) -> bool:
    """A region launch of the product is still localizing this month (19.5)."""
    return any(r.launched_turn <= state.turn < r.live_turn for r in state.regions_of(product_id))


# --- Phase 5: customers and revenue ---------------------------------------------------------


@dataclass(frozen=True, slots=True)
class MarketOutcome:
    state: GameState
    entries: tuple[LedgerEntry, ...]
    logs: tuple[LogItem, ...]
    revenue: Mapping[int, Cents]  # company id -> this month's revenue (MRR)
    flows: Mapping[FlowKey, Flow]
    # M31 (44.1): units sold outside the home region, (product id, region, segment) -> units
    regional_units: Mapping[tuple[int, str, str], float] = field(default_factory=dict)
    # M57r-A (review 10 item 11): (company id, region) -> (revenue booked, at the prices as set)
    # for companies with books: what FxMonth reports, so it matches the ledger
    booked_by_region: Mapping[tuple[int, str], tuple[int, int]] = field(default_factory=dict)


def run_markets(
    state: GameState,
    rng: RngFactory,
    balance: Balance,
    data: GameData,
    effects: Effects | None = None,
) -> MarketOutcome:
    """Every category and segment in categories.yaml order (11.7), then every other region's
    markets in regions.yaml order (M9, 19.5), then revenue (11.8). `effects`: what demand reads
    from the platforms (M31, 44; none before 2026)."""
    turn = state.turn
    views = _views(state)
    teams: dict[int, Team] = {}
    flows: dict[FlowKey, Flow] = {}
    logs: list[LogItem] = []
    products = {p.id: p for p in state.products}

    def team(product: Product) -> Team:
        if product.id not in teams:
            view = views[product.company_id]
            teams[product.id] = team_of(state, view, product, balance, data)
        return teams[product.id]

    plan = production.build_plan(state, balance, data)  # M12b (26.2): the capacity cap
    regional_units: dict[tuple[int, str, str], float] = {}
    by_market: dict[tuple[str, str], list[ProductSegment]] = {}
    for seg in state.product_segments:
        product = products.get(seg.product_id)
        if product is not None and product.status in SELLING and seg.price_cents is not None:
            by_market.setdefault((product.category, seg.segment), []).append(seg)
    geo = reach_context(state, balance, data)
    home = geo.home if geo is not None else None
    access = geo_sales.access_map(state, balance, data)  # M22 (39.3): export controls
    access = medical_gate.merge(access, state, balance, data)  # M41 (50): clearances
    for cat in data.categories:
        for market_def in cat.markets:
            entries = by_market.get((cat.key, market_def.segment), [])
            market = state.market(cat.key, market_def.segment)
            if not entries or market is None:
                continue
            key: tuple[int, ...] = (
                data.category_index(cat.key),
                data.segment_index(market_def.segment),
            )
            state, done, more = _run_segment(
                state,
                rng,
                balance,
                data,
                products,
                team,
                geo,
                home,
                entries,
                market.addressable,
                key,
                plan,
                access,
                effects,
            )
            for s in done:
                flows[(s.product_id, s.segment)] = done[s]
            logs += more

    # Other regions (M9, 19.5): the same steps with the region's own key and reach rules.
    if geo is not None and state.regional_segments:
        regional: dict[tuple[str, str, str], list[RegionalSegment]] = {}
        for rseg in state.regional_segments:
            product = products.get(rseg.product_id)
            launch = state.product_region(rseg.product_id, rseg.region)
            if (
                product is not None
                and product.status in SELLING
                and rseg.price_cents is not None
                and launch is not None
                and launch.live(turn)
            ):
                regional.setdefault((product.category, rseg.segment, rseg.region), []).append(rseg)
        for region in data.region_keys:
            for cat in data.categories:
                for market_def in cat.markets:
                    rentries = regional.get((cat.key, market_def.segment, region), [])
                    rmarket = state.regional_market(cat.key, market_def.segment, region)
                    if not rentries or rmarket is None:
                        continue
                    key = (
                        data.category_index(cat.key),
                        data.segment_index(market_def.segment),
                        data.region_index(region),
                    )
                    state, rdone, more = _run_segment(
                        state,
                        rng,
                        balance,
                        data,
                        products,
                        team,
                        geo,
                        region,
                        rentries,
                        rmarket.addressable,
                        key,
                        plan,
                        access,
                        effects,
                    )
                    for rs, rflow in rdone.items():
                        if rflow.units:
                            regional_units[(rs.product_id, region, rs.segment)] = rflow.units
                    logs += more

    # M12a (22.3): the player's Cloud hosting customers fit its spare capacity.
    state, removed = cloud.trim_to_capacity(state, balance, data)
    for trimmed, gone in removed.items():
        if trimmed in flows:
            flows[trimmed] = replace(flows[trimmed], new=max(0.0, flows[trimmed].new - gone))
    # M12b (26.2): contract-manufacturing customers fit the spare plant capacity.
    state, removed, cm_sold = cm_market.trim_to_capacity(state, plan, balance, data)
    for trimmed, gone in removed.items():
        if trimmed in flows:
            flows[trimmed] = replace(flows[trimmed], new=max(0.0, flows[trimmed].new - gone))
    state, entries_out, revenue, flows, more_logs, by_region = _revenue(
        state, flows, data, regional_units, plan, effects, home_region_of(state, balance, data)
    )
    running = any(c.running(state.turn) for c in state.production_contracts)
    deals = any(d.status == "active" for d in state.commodity_deals)  # M17 (33.3)
    supplied = bool(state.own_supply) or bool(state.fabs)  # M20 (36.1-36.2), M21 (38.2)
    if plan is not None or cm_sold or state.production or running or deals or supplied:
        before = {row.product_id: row.lost_units for row in state.production}
        state, made = production.settle(state, plan, cm_sold, balance, data)
        state, hedged = offtake.settle_month(state, balance, data)
        state, taken = refining_phase.settle_month(state, balance, data)
        entries_out = (*entries_out, *made, *hedged, *taken)
        more_logs += production_notes(state, plan, before)
    return MarketOutcome(
        state=state,
        entries=entries_out,
        logs=tuple(logs + more_logs),
        revenue=revenue,
        flows=flows,
        regional_units=regional_units,
        booked_by_region=by_region,
    )


def _rival_unit_cents(market_cents: int, price: int | None, share: float | None) -> Fraction:
    """A rival's cost of goods a unit: the market's hosting_cents, or `share` of its own price
    (M38, 49.1: cars)."""
    if share is None:
        return Fraction(market_cents)
    return exact(price or 0) * exact(share)


def _times(appeal: float | None, factor: float) -> float | None:
    return None if appeal is None else appeal * factor


def reach_bands(reach: Mapping[int, float]) -> tuple[tuple[float, frozenset[int]], ...]:
    """72.1 (M78): a region's buyers split by which of the lines with a limited reach can serve
    them, as (share of the buyers, those lines). Networks cover the densest places first, so a
    smaller reach lies inside a larger one."""
    order = sorted(((r, pid) for pid, r in reach.items()), reverse=True)
    bands: list[tuple[float, frozenset[int]]] = []
    served: set[int] = set()
    above = 1.0
    for r, pid in order:
        if above > r:
            bands.append((above - r, frozenset(served)))
        served.add(pid)
        above = r
    if above > 0:
        bands.append((above, frozenset(served)))
    return tuple(bands)


def _run_segment[S: (ProductSegment, RegionalSegment)](
    state: GameState,
    rng: RngFactory,
    balance: Balance,
    data: GameData,
    products: Mapping[int, Product],
    team: Callable[[Product], Team],
    geo: ReachContext | None,
    region: str | None,
    entries: list[S],
    addressable: float,
    key: tuple[int, ...],
    plan: production.ProductionPlan | None = None,
    access: Mapping[tuple[int, str], geo_sales.Access] | None = None,
    effects: Effects | None = None,
) -> tuple[GameState, dict[S, Flow], list[LogItem]]:
    """One market segment's month (11.6-11.7): churn, in play, choice and new customers.
    `region` None or the home region: v1's market; another region: its prices, awareness
    and sellers (19.5). `key` is the `market` stream key. In a unit-sale market (M12b,
    26.1) the base churn is the replacement cycle, each new customer buys its units, and the
    player's products sell at most what `plan` lets them make; the rest goes to the next-best
    product. M22 (39.3): `access` closes a product's blocked share of the region's new
    customers (but for those still winding down) and sells its variant share at the
    variant's lower quality: its choice share there is the one at that quality."""
    mb = balance.market
    here = region if region is not None else (geo.home if geo is not None else None)
    limits = {
        s.product_id: access[(s.product_id, here)]
        for s in entries
        if access and here is not None and (s.product_id, here) in access
    }
    turn = state.turn
    logs: list[LogItem] = []
    seg_key = entries[0].segment
    seg_def = data.segment(seg_key)
    category_def = data.category(products[entries[0].product_id].category)
    base_churn = f.unit_base_churn(category_def, seg_def.base_churn, seg_key)
    index = (
        geo.price_index(region, category_def.key) if geo is not None and region is not None else 1.0
    )

    def power(product: Product) -> float:
        return 1.0 if product.is_static else team(product).pricing_power

    def churn_mult(product: Product) -> float:
        platform = effects.churn_mult.get(product.id, 1.0) if effects else 1.0  # M31 (44.3)
        return platform * (1.0 if product.is_static else team(product).churn_mult)

    def bonus(product_id: int) -> float:  # M31 (44.3, 44.7): catalogue and standards points
        return effects.bonus(product_id, here) if effects else 0.0

    def platform_appeal(product_id: int) -> float:  # M31 (44.5): self-preferencing
        if not effects:
            return 1.0
        # M40 (56.3): a segment the product cannot serve (direct-to-device without its satellites)
        return effects.appeal(product_id, here) * effects.in_segment(product_id, here, seg_key)

    def weighed(s: S) -> int | None:  # M38 (49.5): the price less a subsidy buyers get
        if s.price_cents is None or not effects or not effects.price_cut:
            return s.price_cents
        return max(1, s.price_cents - round(effects.cut(s.product_id, here)))

    hard = challenges.rival_quality_mult(state, balance)  # M51 (63.2): Hard rivals

    def weighed_product(product: Product) -> Product:
        if hard == 1 or not challenges.is_rival_product(state, product.company_id):
            return product
        return replace(product, quality=min(SCORE_MAX, product.quality * hard))

    appeals = {
        s.product_id: _times(
            price_appeal(
                weighed_product(products[s.product_id]),
                seg_key,
                weighed(s),
                data,
                turn,
                power(products[s.product_id]),
                index,
                bonus(s.product_id),
            ),
            first_mover_appeal(  # 27.3 (M13b): the first mover's window
                state, data, balance, products[s.product_id].company_id, category_def.key
            )
            * platform_appeal(s.product_id),
        )
        for s in entries
    }
    live = [s for s in entries if products[s.product_id].status == "live"]
    # M78 (72.1): lines that reach only part of the region's buyers (telecom networks)
    reach = (
        {s.product_id: r for s in entries if (r := effects.reach(s.product_id, here)) < 1.0}
        if effects and effects.reach_share
        else {}
    )
    bands = reach_bands(reach)

    def offered(product_id: int, there: frozenset[int]) -> bool:
        return product_id not in reach or product_id in there

    def best_in(there: frozenset[int]) -> float:
        return max(
            (appeals[s.product_id] or 0.0 for s in live if offered(s.product_id, there)),
            default=0.0,
        )

    best_by = {there: best_in(there) for _, there in bands}
    everywhere: frozenset[int] = frozenset()

    def churn(s: S) -> float:
        """The month's churn: at the best offer where the line's customers are."""
        p = products[s.product_id]

        def at(there: frozenset[int]) -> float:
            return f.churn_rate(
                base_churn * churn_mult(p),  # 18.3, 18.4; 26.1
                best_by[there],
                appeals[p.id] or 0.0,
                p.quality,
                p.status == "sunset",
                mb,
            )

        if not reach:
            return at(everywhere)
        rates = [(share, at(there)) for share, there in bands if offered(p.id, there)]
        if not rates:  # a line that reaches nobody keeps nobody
            return 1.0
        return sum(share * rate for share, rate in rates) / sum(share for share, _ in rates)

    def choice(appeal: Mapping[int, float | None]) -> list[float]:
        """Each live line's share of the buyers in play, over the reach bands (72.1)."""
        if not reach:
            return f.choice_shares(
                [appeal[s.product_id] or 0.0 for s in live], seg_def.outside_option, mb
            )[0]
        out = [0.0] * len(live)
        for share, there in bands:
            here_shares, _ = f.choice_shares(
                [
                    (appeal[s.product_id] or 0.0) if offered(s.product_id, there) else 0.0
                    for s in live
                ],
                seg_def.outside_option,
                mb,
            )
            out = [a + share * b for a, b in zip(out, here_shares, strict=True)]
        return out

    total = sum(s.customers for s in entries)
    unserved = max(0.0, addressable - total)
    churned = {s.product_id: s.customers * churn(s) for s in entries}
    gen = rng.stream(turn, "market", *key)
    noise = max(0.0, 1 + float(gen.normal(0, mb.demand_noise_sd)))
    adoption = seg_def.adoption * macro.adoption_factor(state, seg_def.key, balance)  # 20.1
    category_key = products[entries[0].product_id].category
    adoption *= eras.adoption_factor(state, data, category_key, seg_key)  # M11 (21.4)
    pool = sum(churned.values()) + adoption * unserved
    # In-play customers come from those who churned and the unserved, never more.
    in_play = min(pool * noise, sum(churned.values()) + unserved)
    shares = choice(appeals)
    if any(a.variant > 0 for a in limits.values()):  # M22 (39.3): the variant's share
        penalty = balance.geopolitics.variant.quality_penalty
        lowered = dict(appeals)
        for s in live:
            a = limits.get(s.product_id)
            if a is not None and a.variant > 0:
                p = products[s.product_id]
                q = weighed_product(p).quality  # M51: a rival's quality under Hard rivals
                low = replace(p, quality=max(0.0, q - penalty))
                lowered[s.product_id] = _times(
                    price_appeal(
                        low, seg_key, weighed(s), data, turn, power(p), index, bonus(p.id)
                    ),
                    first_mover_appeal(state, data, balance, p.company_id, category_def.key)
                    * platform_appeal(p.id),
                )
        low_shares = choice(lowered)
        shares = [
            sh * (1 - v) + lo * v
            for s, sh, lo in zip(live, shares, low_shares, strict=True)
            for v in [limits[s.product_id].variant if s.product_id in limits else 0.0]
        ]
    won = {s.product_id: 0.0 for s in entries}
    limited: set[int] = set()
    capacity_notes: dict[int, tuple[int, float, float, float]] = {}  # 23.4, M10b
    for s, share in zip(live, shares, strict=True):
        product = products[s.product_id]
        wanted = in_play * share
        if product.is_static:
            won[s.product_id] = wanted
        elif seg_def.reach == "self_serve":
            aware = f.awareness(product.brand, mb) * team(product).awareness_mult  # CMO (18.3)
            if geo is not None and region is not None:
                aware *= geo.awareness_factor(product.company_id, region, product.id)  # 19.5, 23.5
                aware *= execution_factor(state, "region", product.id, balance, region)  # 27.1
            won[s.product_id] = wanted * min(1.0, aware)
        else:
            t = team(product)
            if geo is not None and region is not None and geo.splits(product.company_id):
                cap = t.capacity_weighted(
                    seg_key, balance, geo.seller_weights((x.person_id for x in t.sellers), region)
                )
            else:
                cap = t.capacity(seg_key, balance)
            if geo is not None and region is not None:  # a region pitch's ramp (27.1, M13b)
                cap *= execution_factor(state, "region", product.id, balance, region)
            won[s.product_id] = min(wanted, cap)
            if wanted > cap:
                limited.add(s.product_id)
                # The note's numbers as the player can judge them (23.4, ADR-0007).
                shown = shown_team(
                    state, product.company_id, t, data.category(product.category), balance
                )
                sellers = len(t.sellers)
                full = t.capacity(seg_key, balance)
                seen = cap * shown.capacity(seg_key, balance) / full if full else cap
                rate = balance.products.seller_rate.get(seg_key, 0.0)
                per = seen / sellers if sellers else f.seller_capacity(rate, (1.0,))
                capacity_notes[s.product_id] = (sellers, seen, wanted, per)
    lost = 0.0
    for pid, a in limits.items():  # M22 (39.3): the blocked share cannot buy, but for
        # customers still winding down there (sales.exits)
        row = next(x for x in entries if x.product_id == pid)
        winding = geo_sales.winding(state, pid, here or "", seg_key, row.customers)
        before = won[pid]
        won[pid] *= max(0.0, 1 - max(0.0, a.blocked - winding))
        lost += before - won[pid]
    if lost > 0 and balance.geopolitics.rivals_controlled:
        # M23a (39.3): the buyers a blocked product cannot serve choose among the products free
        # in the region (a Chinese rival where a US one is shut out), by their choice shares
        free = {
            s.product_id: share
            for s, share in zip(live, shares, strict=True)
            if s.product_id not in limits and share > 0
        }
        total = sum(free.values())
        for pid, share in free.items():
            won[pid] += lost * share / total
    upc = category_def.market(seg_key).units_per_customer if category_def.sells_units else 0.0
    if plan is not None and category_def.sells_units:
        won = _cap_units(live, appeals, won, upc, plan)
    done: dict[S, Flow] = {}
    home_rows: list[ProductSegment] = []
    regional_rows: list[RegionalSegment] = []
    for s in entries:
        product = products[s.product_id]
        customers = max(0.0, s.customers - churned[s.product_id] + won[s.product_id])
        capacity_limited = s.product_id in limited
        if capacity_limited and not s.capacity_limited:
            sellers, cap, wanted, per = capacity_notes[s.product_id]
            logs.append(
                inbox_item(
                    turn,
                    product.company_id,
                    "sales_capacity_limited",
                    link_kind=PRODUCT_LINK,
                    link_id=product.id,
                    product=product.name,
                    segment=seg_def.label,
                    sellers=f"{sellers} seller{'s' if sellers != 1 else ''}",
                    cap=f"{cap:,.0f}",
                    wanted=f"{wanted:,.0f}",
                    per_seller=f"{per:,.0f}",
                )
            )
        updated = replace(s, customers=customers, capacity_limited=capacity_limited)
        if isinstance(updated, ProductSegment):
            home_rows.append(updated)
        else:
            regional_rows.append(updated)
        done[s] = Flow(
            new=won[s.product_id], churned=churned[s.product_id], units=won[s.product_id] * upc
        )
    return with_segments(state, home_rows, regional_rows), done, logs


def _cap_units[S: (ProductSegment, RegionalSegment)](
    live: list[S],
    appeals: Mapping[int, float | None],
    won: dict[int, float],
    upc: float,
    plan: production.ProductionPlan,
) -> dict[int, float]:
    """The capacity cap (26.1): best appeal first, each capped product makes what it can;
    customers it cannot serve go to the next-best product that still can (uncapped rivals
    always can). Customers nobody can serve stay unserved."""
    out = dict(won)
    order = sorted(live, key=lambda s: (-(appeals[s.product_id] or 0.0), s.product_id))
    spill = 0.0
    for s in order:
        pid = s.product_id
        want = out[pid] + spill
        spill = 0.0
        if not plan.is_capped(pid):
            out[pid] = want
            continue
        made = plan.take(pid, want * upc) / upc if upc > 0 else 0.0
        if made < want:
            plan.lose(pid, (want - made) * upc)
            spill = want - made
        out[pid] = made
    return out


TYPICAL_BUILDER_OUTPUT = 1.0  # tunable-exempt: d = 10, m = 1, t = 1 (11.4)


def builders_to_add(output: float, builders: int, needed: float) -> int:
    """About how many more builders like the current ones reach `needed` output (23.4)."""
    if output >= needed:
        return 0
    if builders == 0 or output <= 0:  # nobody yet: builders of typical output (o = 1, 11.4)
        return math.ceil(needed / TYPICAL_BUILDER_OUTPUT)
    return math.ceil((needed - output) / (output / builders))


def _slipping(
    turn: int, product: Product, team: Team, output: float, scope: float, pb: ProductsBalance
) -> LogItem:
    """23.4: nobody is working on it, or its team is too small (with the numbers)."""
    if not team.builders:
        return inbox_item(
            turn,
            product.company_id,
            "product_rotting",
            link_kind=PRODUCT_LINK,
            link_id=product.id,
            product=product.name,
        )
    needed = pb.rot_threshold * scope
    add = builders_to_add(output, len(team.builders), needed)
    return inbox_item(
        turn,
        product.company_id,
        "product_understaffed",
        link_kind=PRODUCT_LINK,
        link_id=product.id,
        product=product.name,
        output=f"{output:.1f}",
        needed=f"{needed:.1f}",
        full_speed=f"{scope:g}",
        builders=f"{add} builder{'s' if add != 1 else ''}",
    )


def _revenue(
    state: GameState,
    flows: dict[FlowKey, Flow],
    data: GameData,
    regional_units: Mapping[tuple[int, str, str], float] | None = None,
    plan: production.ProductionPlan | None = None,
    effects: Effects | None = None,
    home: str = "",
) -> tuple[
    GameState,
    tuple[LedgerEntry, ...],
    dict[int, Cents],
    dict[FlowKey, Flow],
    list[LogItem],
    dict[tuple[int, str], tuple[int, int]],
]:
    """round(C x price) per segment for companies with books; in a unit-sale market (M12b,
    26.1) round(units sold x price), and a rival's abstract cost of goods (the market's
    hosting_cents a unit; the player's is `production.settle`'s). Sunset products whose last
    customers left retire (11.2, 11.8)."""
    regional_units = regional_units or {}
    turn = state.turn
    entries: list[LedgerEntry] = []
    revenue: dict[int, Cents] = {c.id: 0 for c in state.ledger_companies()}
    fx_price = effects.fx_price if effects is not None else {}  # M54 (64.4): translated prices
    by_region: dict[tuple[int, str], tuple[int, int]] = {}

    def note(company_id: int, region: str, amount: int, as_set: int) -> None:
        a, b = by_region.get((company_id, region), (0, 0))
        by_region[(company_id, region)] = (a + amount, b + as_set)

    def booked_price(product_id: int, region: str, segment: str, price: int | None) -> int:
        if price is None:
            return 0
        return fx_price.get((product_id, region, segment), price) if fx_price else price

    logs: list[LogItem] = []
    for product in state.products:
        if product.status not in SELLING:
            continue
        segments = state.segments_of(product.id)
        abroad = state.regional_segments_of(product.id)
        booked = 0
        category = data.category(product.category)
        units_sold = 0.0
        # M31 (44.6): an open-sourced product books only its paid tier
        paid = effects.revenue_share.get(product.id, 1.0) if effects else 1.0
        if product.company_id in revenue:
            for seg in segments:
                key = (product.id, seg.segment)
                # M54 (64.4): the price translated at this month's index (as set otherwise)
                price = booked_price(product.id, home, seg.segment, seg.price_cents)
                if category.sells_units:
                    sold = flows.get(key, Flow()).units
                    units_sold += sold
                    amount = times(price, sold)
                    as_set = times(seg.price_cents or 0, sold)
                else:
                    amount = times(price, seg.customers, paid)
                    as_set = times(seg.price_cents or 0, seg.customers, paid)
                booked += amount
                note(product.company_id, home, amount, as_set)
                flows[key] = replace(flows.get(key, Flow()), revenue_cents=amount)
            for rseg in abroad:  # other regions (M9, 19.5)
                price = booked_price(product.id, rseg.region, rseg.segment, rseg.price_cents)
                if category.sells_units:
                    sold = regional_units.get((product.id, rseg.region, rseg.segment), 0.0)
                    units_sold += sold
                    amount = times(price, sold)
                    as_set = times(rseg.price_cents or 0, sold)
                else:
                    amount = times(price, rseg.customers, paid)
                    as_set = times(rseg.price_cents or 0, rseg.customers, paid)
                booked += amount
                note(product.company_id, rseg.region, amount, as_set)
            if category.sells_units and units_sold and not (plan and plan.is_capped(product.id)):
                share = category.rival_cost_share  # M38 (49.1): a share of its own price
                cogs = round(
                    sum(
                        (
                            exact(flows.get((product.id, seg.segment), Flow()).units)
                            * _rival_unit_cents(
                                category.market(seg.segment).hosting_cents, seg.price_cents, share
                            )
                            for seg in segments
                        ),
                        Fraction(),
                    )
                    + sum(
                        (
                            exact(regional_units.get((product.id, r.region, r.segment), 0.0))
                            * _rival_unit_cents(
                                category.market(r.segment).hosting_cents, r.price_cents, share
                            )
                            for r in abroad
                        ),
                        Fraction(),
                    )
                )
                if cogs:  # a rival's abstract cost of goods (M12b, 26.3)
                    entries.append(
                        LedgerEntry.transfer(
                            turn=turn,
                            entity_id=product.company_id,
                            memo=f"Cost of goods: {product.name}",
                            debit=COGS,
                            credit=CASH,
                            amount=cogs,
                        )
                    )
            if booked:
                d = product.division_id  # the product's division (M8, 18.1)
                entries.append(
                    LedgerEntry(
                        turn=turn,
                        entity_id=product.company_id,
                        memo=f"Revenue: {product.name}",
                        lines=(
                            ledger_line(CASH, booked, d),
                            ledger_line(REVENUE_SUBSCRIPTIONS, -booked, d),
                        ),
                    )
                )
            revenue[product.company_id] += booked
        top = max(segments, key=lambda s: s.customers, default=None)
        if (
            product.first_customer_turn is None
            and product.company_id == state.player.id  # a note for the player only (M5)
            and top is not None
            and top.customers >= CUSTOMER_ROUNDING
        ):
            product = replace(product, first_customer_turn=turn)
            state = with_product(state, product)
            logs.append(
                inbox_item(
                    turn,
                    product.company_id,
                    "first_customer",
                    link_kind=PRODUCT_LINK,
                    link_id=product.id,
                    product=product.name,
                    segment=data.segment(top.segment).label,
                    revenue_cents=booked,
                )
            )
        everyone = [s.customers for s in segments] + [r.customers for r in abroad]
        if product.status == "sunset" and all(c < CUSTOMER_ROUNDING for c in everyone):
            for seg in segments:
                state = with_product_segment(state, replace(seg, customers=0.0))
            for rseg in abroad:
                state = with_regional_segment(state, replace(rseg, customers=0.0))
            state = with_product(state, replace(product, status="retired", retired_turn=turn))
            state = release_assignments(state, product.id)
    return state, tuple(entries), revenue, flows, logs, by_region


def release_assignments(state: GameState, product_id: int) -> GameState:
    """Units (and the root) working on a retired product become free (11.3)."""
    for company in state.companies:
        if company.root_product_id == product_id:
            state = with_company(state, replace(company, root_product_id=None))
    for unit in state.units:
        if unit.product_id == product_id:
            state = with_unit(state, replace(unit, product_id=None))
    return state


def projected_revenue(state: GameState, company_id: int) -> Cents:
    """This month's revenue at the current customers and prices: round(C x price) per
    segment of every selling product, as phase 5 would book it before this month's flows."""
    total = 0
    for product in state.company_products(company_id):
        if product.status not in SELLING:
            continue
        rows: list[ProductSegment | RegionalSegment] = [
            *state.segments_of(product.id),
            *state.regional_segments_of(product.id),
        ]
        total += sum(times(s.price_cents, s.customers) for s in rows if s.price_cents is not None)
    return total


# --- Phase 6: hosting and marketing ---------------------------------------------------------


def product_costs_by_division(
    state: GameState, company_id: int, data: GameData, balance: Balance | None = None
) -> tuple[dict[int | None, Cents], dict[int | None, Cents]]:
    """(hosting, marketing) per division (None = corporate) for one company this month:
    round(C x h) per segment of every selling product, and the budget of every product that
    is not retired (11.8, 18.1). With `balance`, the share of each product's hosting in a
    region that the company's own data centres serve comes off (M12a, 22.2): none for a
    company that never builds, so its costs are exactly as before."""
    hosting: dict[int | None, Cents] = {}
    marketing: dict[int | None, Cents] = {}
    ai = macro.ai_index(state, data)  # M10 (20.1)
    alloc = None
    if balance is not None and state.company_facilities(company_id):  # M12a (22.2)
        alloc = compute.allocate(state, company_id, balance, data)
        home = compute.home_region_of(state, balance, data)
    cost_home = home_region_of(state, balance, data) if balance is not None else None
    for product in state.company_products(company_id):
        if product.status == "retired":
            continue
        d = product.division_id
        marketing[d] = marketing.get(d, 0) + product.marketing_budget_cents
        if product.status not in SELLING:
            continue
        category = data.category(product.category)
        if category.sells_units:  # M12b (26.1): goods cost at sale, no hosting
            continue
        by_region: dict[str | None, Cents] = {None: 0}
        for seg in state.segments_of(product.id):
            h = f.hosting_cents(category, seg.segment, ai)
            by_region[None] += round(seg.customers * h)
        for rseg in state.regional_segments_of(product.id):  # other regions (M9)
            h = f.hosting_cents(category, rseg.segment, ai)
            if category.price_index is not None and cost_home is not None:  # M53 (62.1)
                ratio = cost_ratio(rseg.region, cost_home, data, category.key)
                cost = round(exact(rseg.customers) * exact(h) * ratio)
            else:
                cost = round(rseg.customers * h)
            by_region[rseg.region] = by_region.get(rseg.region, 0) + cost
        hosting[d] = hosting.get(d, 0) + sum(by_region.values())
        if alloc is not None:
            if category.capacity_market:  # its CU come from the company's own capacity
                saved = exact_product(sum(by_region.values()), alloc.sold_share)
            else:
                saved = sum(
                    (
                        exact_product(
                            amount, alloc.served_share(product.id, home if r is None else r)
                        )
                        for r, amount in by_region.items()
                    ),
                    Fraction(0),
                )
            hosting[d] -= round(saved)
    return hosting, marketing


def product_costs(
    state: GameState, company_id: int, data: GameData, balance: Balance | None = None
) -> tuple[Cents, Cents]:
    """(hosting, marketing) for one company this month (11.8); own capacity with `balance`."""
    hosting, marketing = product_costs_by_division(state, company_id, data, balance)
    return sum(hosting.values()), sum(marketing.values())


# --- Phase 9: brand and demand --------------------------------------------------------------


def brand_and_demand(state: GameState, balance: Balance, data: GameData) -> GameState:
    """Brand toward B* for every developing product (11.5); demand grows (11.1)."""
    pb = balance.products
    views = _views(state)
    for product in state.products:
        if product.status == "retired" or product.is_static:
            continue
        category = data.category(product.category)
        team = team_of(state, views[product.company_id], product, balance, data)
        mk = f.marketing_points(product.marketing_budget_cents, team.mu, pb)
        mk *= team.marketing_mult  # support and CMO (M8, 18.5)
        target = f.target_brand(mk, category.brand_constant)
        if team.brand_mult != 1:  # CMO (18.3), at most 100
            target = min(float(SCORE_MAX), target * team.brand_mult)
        if team.tech.brand_points:  # the first mover's head start (M11, 21.4), at most 100
            target = min(float(SCORE_MAX), target + team.tech.brand_points)
        if bonus := brand_bonus(state, product.company_id, balance):  # Most innovative (30.4)
            target = min(float(SCORE_MAX), target + bonus)
        climate = consumer_brand(state, product.company_id, balance)  # M24 (32.3)
        if state.power_world.brand:  # M32 (46.4): the last emissions disclosure
            from tst.sim.power.disclosure import brand_points

            climate += brand_points(state, product.company_id)
        if climate and any(s.segment == CONSUMER for s in state.segments_of(product.id)):
            target = max(0.0, min(float(SCORE_MAX), target + climate))
        state = with_product(state, replace(product, brand=f.next_brand(product.brand, target, pb)))
    year = turn_to_ym(state.turn)[0]
    # M28 (41.6): from 2026 a region's demand also moves with its cycle (none before)
    cycling = bool(state.region_cycles)
    # M43a (54.1): from 2026 growth fades as a market nears its ceiling, and never passes it
    sat = saturation.active(state, balance, data)
    home = home_region_of(state, balance, data) if cycling or sat else ""
    values: dict[saturation.Key, float] = {}
    caps: dict[saturation.Key, float] = {}
    if sat:
        rows = [(m.category, m.segment, home, m.addressable) for m in state.markets]
        rows += [(r.category, r.segment, r.region, r.addressable) for r in state.regional_markets]
        values = saturation.market_values(state, rows, data, home)
        caps = saturation.ceilings(
            state, balance, data, (k for k in values if saturation.grows(data, k[0]))
        )

    def fade(g: float, category: str, region: str) -> float:
        cap = caps.get((category, region))
        return g if cap is None else g * saturation.factor(values[(category, region)], cap)

    grown = []
    for market in state.markets:  # base growth plus era boosts (M11, 21.4)
        g = fade(
            eras.annual_growth(state, data, market.category, market.segment), market.category, home
        )
        growth = float(dmath.pow(1 + g, 1 / MONTHS_PER_YEAR))
        if cycling:
            growth *= cycle_ratio(state, home, state.turn)
        grown.append(replace(market, addressable=market.addressable * growth))
    grown_regional = []
    for rmarket in state.regional_markets:  # the category's growth x the region's (M9, 19.5)
        g = eras.annual_growth(state, data, rmarket.category, rmarket.segment)
        g = fade(g, rmarket.category, rmarket.region)
        growth = regional_monthly_growth(data, rmarket.category, rmarket.region, year, g)
        if cycling:
            growth *= cycle_ratio(state, rmarket.region, state.turn)
        grown_regional.append(replace(rmarket, addressable=rmarket.addressable * growth))
    if caps:
        grown, grown_regional = saturation.clamp(
            state, data, home, caps, values, grown, grown_regional
        )
    # M30: growth reads neither collection, so each is rebuilt once (an upsert a market
    # copied the whole tuple); the upserts' result when keys are sorted and unique
    return with_all_markets(state, grown, grown_regional)


def regions_going_live(state: GameState, data: GameData) -> tuple[LogItem, ...]:
    """Phase 9: an inbox note for each of the player's products that goes live in a region
    next month (its localization ends; 19.5)."""
    player = state.player.id
    out: list[LogItem] = []
    for launch in state.product_regions:
        product = state.product(launch.product_id)
        if product is None or product.company_id != player or launch.live_turn != state.turn + 1:
            continue
        if launch.launched_turn == launch.live_turn:
            continue
        out.append(
            inbox_item(
                state.turn,
                player,
                "region_live",
                link_kind=PRODUCT_LINK,
                link_id=product.id,
                product=product.name,
                region=data.region(launch.region).label,
            )
        )
    return tuple(out)


# --- Phase 10: stages from revenue ----------------------------------------------------------


def arr_stages(
    state: GameState, revenue: Mapping[int, Cents], balance: Balance
) -> tuple[GameState, tuple[LogItem, ...]]:
    """ARR = 12 x MRR. Stage 2 from $1M, stage 3 from $20M; stages only rise (11.11).
    The inbox notes the highest ARR milestone passed for the first time."""
    logs: list[LogItem] = []
    for company in state.ledger_companies():
        mrr = revenue.get(company.id, 0)
        arr = arr_of(mrr)
        stage = company.stage
        for gate, threshold in sorted(balance.stages.arr_cents.items()):
            if arr >= threshold and stage < gate:
                stage = gate
        passed = [m for m in balance.products.arr_milestones_cents if arr >= m]
        milestone = company.arr_milestone_cents
        if passed and passed[-1] > milestone and company.is_player:  # rivals: no notes (M5)
            milestone = passed[-1]
            logs.append(
                inbox_item(
                    state.turn,
                    company.id,
                    "arr_milestone",
                    milestone_cents=milestone,
                    arr_cents=arr,
                    mrr_cents=mrr,
                )
            )
        if (stage, milestone) != (company.stage, company.arr_milestone_cents):
            state = with_company(
                state,
                replace(reach_stage(company, stage, state.turn), arr_milestone_cents=milestone),
            )
    return state, tuple(logs)


def arr_of(mrr_cents: Cents) -> Cents:
    """ARR = 12 x MRR (11.8)."""
    return mrr_cents * MONTHS_PER_YEAR


# --- Phase 11: history ----------------------------------------------------------------------


def month_history(
    state: GameState, flows: Mapping[FlowKey, Flow], data: GameData, balance: Balance
) -> tuple[ProductMonth, ...]:
    """Month-end rows for every product that was not already retired, by product and segment."""
    turn = state.turn
    rows = []
    products = {p.id: p for p in state.products}
    for seg in state.product_segments:
        product = products.get(seg.product_id)
        if product is None or (product.status == "retired" and product.retired_turn != turn):
            continue
        flow = flows.get((seg.product_id, seg.segment), Flow())
        rows.append(
            ProductMonth(
                turn=turn,
                product_id=product.id,
                segment=seg.segment,
                quality=product.quality,
                feature_score=current_feature(product, data, turn),
                brand=product.brand,
                appeal=segment_appeal(
                    product, seg, data, turn, pricing_power(state, product, balance)
                ),
                customers=seg.customers,
                new=flow.new,
                churned=flow.churned,
                revenue_cents=flow.revenue_cents,
            )
        )
    return tuple(rows)


def production_notes(
    state: GameState, plan: production.ProductionPlan | None, before: Mapping[int, float]
) -> list[LogItem]:
    """M12b (26.1): an inbox note when one of the player's products first sells out (demand
    above its capacity lost to rivals), not again while it stays sold out."""
    if plan is None:
        return []
    out: list[LogItem] = []
    for row in state.production:
        if row.lost_units <= CUSTOMER_ROUNDING or row.company_id != state.player.id:
            continue
        if before.get(row.product_id, 0.0) > CUSTOMER_ROUNDING:  # still sold out
            continue
        product = state.product(row.product_id)
        if product is None:
            continue
        out.append(
            inbox_item(
                state.turn,
                product.company_id,
                "manufacturing_capacity_limited",
                link_kind=PRODUCT_LINK,
                link_id=product.id,
                product=product.name,
                wanted=f"{row.units + row.lost_units:,.0f}",
                made=f"{row.units:,.0f}",
            )
        )
    return out
