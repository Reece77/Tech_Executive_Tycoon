"""A market business projected on today's terms (docs/formulas.md 72.2, M78).

The month is the engine's own (`products.phases.run_markets` and `brand_and_demand`), played on a
copy of the state that holds one category, always this month: so prices, rivals, taste and the
economy stay as they are today and nothing seeded ahead is read. Demand noise is off, so the
stream (a constant public seed) changes nothing. The market grows as it did over the last year.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import lru_cache
from typing import TYPE_CHECKING

from simcore.kernel import dmath

from tst.sim.automation.limits import salary_month
from tst.sim.calendar import MONTHS_PER_YEAR
from tst.sim.data_models import Balance, GameData
from tst.sim.geo.formulas import price_ratio
from tst.sim.geo.models import ProductRegion, RegionalSegment
from tst.sim.products import phases
from tst.sim.products.models import SELLING, Product, ProductSegment
from tst.sim.rng import RngFactory
from tst.sim.state import GameState, with_all_markets

if TYPE_CHECKING:
    from tst.sim.platforms.phase import Effects
    from tst.sim.products.phases import MarketOutcome

SELLER = "account_executive"  # tunable-exempt: roles.yaml: who sells to businesses
NOBODY = -1  # tunable-exempt: the id of a hypothetical line, which no product has


@lru_cache(maxsize=4)  # tunable-exempt: rule sets kept, not a rule
def _seed() -> RngFactory:
    return RngFactory(0)


def calm(balance: Balance) -> Balance:
    """The balance with no demand noise."""
    market = balance.market.model_copy(update={"demand_noise_sd": 0.0})
    return balance.model_copy(update={"market": market})


def only(state: GameState, category: str, regions: frozenset[str], home: str) -> GameState:
    """The state with one category's products and markets, in the regions asked for (the home
    region's rows go when it is not one of them)."""
    keep = {p.id for p in state.products if p.category == category}
    return state.evolve(
        products=tuple(p for p in state.products if p.id in keep),
        product_segments=tuple(
            s for s in state.product_segments if s.product_id in keep and home in regions
        ),
        regional_segments=tuple(
            s for s in state.regional_segments if s.product_id in keep and s.region in regions
        ),
        product_regions=tuple(
            r for r in state.product_regions if r.product_id in keep and r.region in regions
        ),
        markets=tuple(m for m in state.markets if m.category == category and home in regions),
        regional_markets=tuple(
            m for m in state.regional_markets if m.category == category and m.region in regions
        ),
        production=(),
        production_contracts=(),
        commodity_deals=(),
    )


@dataclass(frozen=True, slots=True)
class Line:
    """The line an order would sell through: the company's own, or a typical new one."""

    state: GameState  # one category, the line selling in the region
    product: Product
    new: bool


def with_line(
    state: GameState,
    company: int,
    category: str,
    regions: str | tuple[str, ...],
    home: str,
    balance: Balance,
    data: GameData,
) -> Line:
    """The company's best line of a category on sale in the regions at its own prices (a region's
    reference price where it has none), or a new one as good as the average line sold there with
    a launch campaign behind it."""
    where = (regions,) if isinstance(regions, str) else regions
    s = only(state, category, frozenset(where), home)
    mine = [p for p in s.products if p.company_id == company and p.status != "retired"]
    own = max(mine, key=lambda p: (p.status in SELLING, p.quality, -p.id), default=None)
    if own is None:
        others = [p for p in s.products if p.status in SELLING]
        n = max(1, len(others))
        pb = balance.scaleview.preview
        own = Product(
            id=NOBODY,
            company_id=company,
            category=category,
            name="A new line",
            status="live",
            quality=sum(p.quality for p in others) / n,
            feature_points=sum(p.feature_points for p in others) / n,
            brand=pb.new_line_brand,
            marketing_budget_cents=pb.new_line_marketing_cents,
            created_turn=state.turn,
            launched_turn=state.turn,
        )
    own = replace(own, status="live")
    if sales_led(category, data):  # sold by as many salespeople as it takes (`sellers`)
        own = replace(own, held_feature=phases.current_feature(own, data, state.turn))
    s = s.evolve(
        products=tuple(sorted((*(p for p in s.products if p.id != own.id), own), key=_id)),
    )
    for region in where:
        s = _on_sale(s, own, region, home, data)
    return Line(s, own, own.id == NOBODY)


def sales_led(category: str, data: GameData) -> bool:
    """Whether every segment of the category buys only through salespeople (11.7)."""
    return all(data.segment(m.segment).reach == "sales" for m in data.category(category).markets)


def seller_rate(category: str, balance: Balance, data: GameData) -> float:
    """New customers a month an average salesperson wins (11.3), over the category's segments."""
    rates = balance.products.seller_rate
    markets = data.category(category).markets
    return sum(rates.get(m.segment, 0.0) for m in markets) / len(markets)


def sellers(category: str, wins: float, balance: Balance, data: GameData) -> tuple[int, int]:
    """(salespeople, their pay a month) that win this many customers a month."""
    rate = seller_rate(category, balance, data)
    n = max(1, int(-(-wins // rate))) if rate > 0 else 0
    return n, n * salary_month(SELLER, balance, data)


def _id(p: Product) -> int:
    return p.id


def _on_sale(s: GameState, own: Product, region: str, home: str, data: GameData) -> GameState:
    """The line on sale in the region: its own prices there, or the reference price."""
    prices = {
        m.segment: max(
            1, round(m.reference_price_cents * price_ratio(region, home, data, own.category))
        )
        for m in data.category(own.category).markets
    }
    if region == home:
        have = {x.segment: x for x in s.product_segments if x.product_id == own.id}
        rows = [
            replace(row, price_cents=row.price_cents or cents)
            if (row := have.get(key)) is not None
            else ProductSegment(own.id, key, cents)
            for key, cents in prices.items()
        ]
        others_rows = [x for x in s.product_segments if x.product_id != own.id]
        return s.evolve(
            product_segments=tuple(
                sorted((*others_rows, *rows), key=lambda x: (x.product_id, x.segment))
            ),
        )

    def here(x: RegionalSegment | ProductRegion) -> bool:
        return x.product_id == own.id and x.region == region

    there = {x.segment: x for x in s.regional_segments if here(x)}
    regional = [
        replace(old, price_cents=old.price_cents or cents)
        if (old := there.get(key)) is not None
        else RegionalSegment(own.id, region, key, cents)
        for key, cents in prices.items()
    ]
    launch = ProductRegion(own.id, region, s.turn, s.turn)
    return s.evolve(
        regional_segments=tuple(
            sorted(
                (*(x for x in s.regional_segments if not here(x)), *regional),
                key=lambda x: (x.product_id, x.region, x.segment),
            )
        ),
        product_regions=tuple(
            sorted(
                (*(x for x in s.product_regions if not here(x)), launch),
                key=lambda x: (x.product_id, x.region),
            )
        ),
    )


def customers(state: GameState, product_id: int) -> float:
    return sum(x.customers for x in state.segments_of(product_id)) + sum(
        x.customers for x in state.regional_segments_of(product_id)
    )


def market_size(state: GameState) -> float:
    """Everyone who could buy in the markets the state holds."""
    return sum(m.addressable for m in state.markets) + sum(
        m.addressable for m in state.regional_markets
    )


def play(
    state: GameState,
    months: int,
    balance: Balance,
    data: GameData,
    effects: Callable[[GameState], Effects | None],
    settle: Callable[[GameState, MarketOutcome], GameState],
    yearly_growth: float,
) -> list[GameState]:
    """The state after each of `months` months on today's terms. `effects`: what demand reads;
    `settle`: the industry's own books and trim after sales; the market also grows by
    `yearly_growth` where its category has no growth of its own (telecom's comes from its
    subscriptions)."""
    b = calm(balance)
    step = float(dmath.pow(1.0 + yearly_growth, 1.0 / MONTHS_PER_YEAR))
    out = []
    for _ in range(months):
        month = phases.run_markets(state, _seed(), b, data, effects(state))
        state = settle(phases.brand_and_demand(month.state, b, data), month)
        if step != 1.0:
            state = with_all_markets(
                state,
                [replace(m, addressable=m.addressable * step) for m in state.markets],
                [replace(m, addressable=m.addressable * step) for m in state.regional_markets],
            )
        out.append(state)
    return out
