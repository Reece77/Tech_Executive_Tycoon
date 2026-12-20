"""The 2010 market: addressable demand and the incumbents (formulas.md 11.1, 11.9, ADR-0017).

Used at new game (turn 0) and when an older save is upgraded (migration 0008), where demand
is grown to the save's turn and incumbents start with the same shares of it.
"""

from __future__ import annotations

from dataclasses import dataclass

from simcore.kernel import dmath
from simcore.kernel.money import BP_DENOMINATOR

from tst.sim.calendar import START_2008, start_turn_of, turn_to_ym, ym_to_turn
from tst.sim.data_models import GameData, IncumbentProduct, incumbent_regions
from tst.sim.geo.formulas import regional_d0, regional_growth, regional_price_cents
from tst.sim.geo.models import ProductRegion, RegionalMarket, RegionalSegment
from tst.sim.hiring.models import INCUMBENT_PRODUCT_BLOCK, INCUMBENT_PRODUCT_IDS_FROM
from tst.sim.products.formulas import held_feature_points, monthly_growth
from tst.sim.products.models import MarketSegment, Product, ProductSegment
from tst.sim.rivals.models import INCUMBENT_KEY
from tst.sim.state import CompanyState


@dataclass(frozen=True, slots=True)
class InitialMarket:
    companies: tuple[CompanyState, ...]
    products: tuple[Product, ...]
    product_segments: tuple[ProductSegment, ...]
    markets: tuple[MarketSegment, ...]
    next_product_id: int
    # M9 (19.5): other regions' markets and the incumbents' sales there
    regional_markets: tuple[RegionalMarket, ...] = ()
    product_regions: tuple[ProductRegion, ...] = ()
    regional_segments: tuple[RegionalSegment, ...] = ()


def addressable_at(data: GameData, category: str, segment: str, turn: int) -> float:
    """D0 grown by (1 + g)^(1/12) for each month before `turn` (11.1, no noise); g is the
    month's year's growth for a category with growth_by_year (18.6)."""
    cat = data.category(category)
    value = cat.market(segment).addressable
    world_2008 = start_turn_of(START_2008)
    if not cat.growth_by_year and turn < world_2008:
        # M50b (60.4): before 2008, the 2008 world's first month shrunk by each earlier
        # month's growth (early_growth), so a 2008 game's demand is unchanged
        value = addressable_at(data, category, segment, world_2008)
        for t in range(turn, world_2008):
            value /= monthly_growth(cat, turn_to_ym(t)[0])
        return value
    if not cat.growth_by_year:
        # money-exact: ratio: customers or market size, not money
        return value * dmath.pow(monthly_growth(cat, 0), turn)
    for t in range(turn):
        value *= monthly_growth(cat, turn_to_ym(t)[0])
    for t in range(turn, 0):  # ADR-0024: before 2010, D0 shrunk by each earlier month's growth
        value /= monthly_growth(cat, turn_to_ym(t)[0])
    return value


def regional_addressable_at(
    data: GameData, category: str, segment: str, region: str, home: str, turn: int
) -> float:
    """A region's D0 (home D0 x size, 19.5) grown at the category's growth x the region's
    multiplier for each month before `turn`."""
    cat = data.category(category)
    value = regional_d0(cat.market(segment).addressable, region, home, data)
    for t in range(turn):
        value *= regional_monthly_growth(data, category, region, turn_to_ym(t)[0])
    for t in range(turn, 0):  # ADR-0024: before 2010, shrunk by each earlier month's growth
        value /= regional_monthly_growth(data, category, region, turn_to_ym(t)[0])
    return value


def regional_monthly_growth(
    data: GameData, category: str, region: str, year: int, growth: float | None = None
) -> float:
    """(1 + g x region multiplier)^(1/12) (19.5); `growth` the category's annual growth this
    month with era boosts (M11, 21.4), else categories.yaml's for the year."""
    g = data.category(category).growth_in(year) if growth is None else growth
    return float(dmath.pow(1 + regional_growth(g, region, data), 1 / 12))


@dataclass(frozen=True, slots=True)
class BuiltProduct:
    """One incumbent product as it starts: the product, its home segments, and its regions'
    launches and segments (19.5)."""

    product: Product
    segments: tuple[ProductSegment, ...]
    regions: tuple[ProductRegion, ...]
    abroad: tuple[RegionalSegment, ...]


def launch_turn(spec: IncumbentProduct) -> int | None:
    """The month an incumbent product joins a game begun before it (M50, ADR-0024): its real
    launch, or January 2010 for one launched during 2010 or later (a 2010 game has it from
    turn 0). None: on sale before the earliest start."""
    if spec.launched is None:
        return None
    return min(ym_to_turn(*spec.launched), 0)


def pending_launch(spec: IncumbentProduct, turn: int) -> bool:
    """Not yet on sale in a game begun at `turn` (only ever true before 2010)."""
    joins = launch_turn(spec)
    return joins is not None and joins > turn


def early_scale(spec: IncumbentProduct, turn: int) -> float | None:
    """A game begun before 2010: the product's customers then over its 2010 customers, if
    listed for the start year (M50, 60.2); None keeps its share of the market then."""
    if turn >= 0:
        return None
    return spec.early_scale.get(turn_to_ym(turn)[0])


def incumbent_product(
    data: GameData,
    spec: IncumbentProduct,
    company_id: int,
    product_id: int,
    turn: int,
    home: str | None,
    regional: bool,
    demand: dict[tuple[str, str], float],
    regional_demand: dict[tuple[str, str, str], float],
    scale: float | None = None,
    empty: bool = False,
) -> BuiltProduct:
    """An incumbent product on sale from `turn` (11.9, 19.5) with its share of `demand`, or
    (M50) `scale` x its share of the 2010 market, or no customers when `empty`."""
    cat = data.category(spec.category)
    product = Product(
        id=product_id,
        company_id=company_id,
        category=spec.category,
        name=spec.name,
        status="live",
        quality=spec.quality,
        feature_points=held_feature_points(spec.features, cat, turn),
        brand=spec.brand,
        marketing_budget_cents=0,
        created_turn=turn,
        launched_turn=turn,
        held_feature=spec.features,
    )

    def home_customers(seg: str, share_bp: int) -> float:
        if empty:
            return 0.0
        base = cat.market(seg).addressable if scale is not None else demand[(cat.key, seg)]
        return base * share_bp / BP_DENOMINATOR * (scale if scale is not None else 1.0)

    def abroad_customers(seg: str, region: str, share_bp: int) -> float:
        if empty:
            return 0.0
        if scale is not None:
            base = regional_addressable_at(data, cat.key, seg, region, home or "", 0)
        else:
            base = regional_demand[(cat.key, seg, region)]
        return base * share_bp / BP_DENOMINATOR * (scale if scale is not None else 1.0)

    segments: list[ProductSegment] = []
    launches: list[ProductRegion] = []
    abroad: list[RegionalSegment] = []
    regions = incumbent_regions(spec)
    # v1 incumbents (no regions listed) sell at home whatever the home region is
    # (19.5: the home region's markets are exactly v1's); regional incumbents only
    # where they are listed.
    at_home = home is None or spec.regions is None or home in regions
    for seg in cat.segment_keys:  # categories.yaml order
        if seg not in spec.segments or not at_home:
            continue
        value = spec.segments[seg]
        segments.append(
            ProductSegment(
                product_id=product_id,
                segment=seg,
                price_cents=value.price_cents,
                customers=home_customers(seg, value.share_bp),
                added_turn=turn,
            )
        )
    for region in regions if regional else ():
        if region == home:
            continue
        launches.append(ProductRegion(product_id, region, turn, turn))
        for seg in cat.segment_keys:
            if seg not in spec.segments:
                continue
            value = spec.segments[seg]
            # A regional incumbent's prices are already its region's (incumbents.yaml).
            price = (
                value.price_cents
                if spec.regions is not None
                else regional_price_cents(
                    value.price_cents, region, home or "", data, category=cat.key
                )
            )
            abroad.append(
                RegionalSegment(
                    product_id=product_id,
                    region=region,
                    segment=seg,
                    price_cents=price,
                    customers=abroad_customers(seg, region, value.share_bp),
                    added_turn=turn,
                )
            )
    return BuiltProduct(product, tuple(segments), tuple(launches), tuple(abroad))


def initial_market(
    data: GameData,
    *,
    turn: int,
    first_company_id: int,
    first_product_id: int,
    home: str | None = None,
    incumbent_blocks: bool = False,
    founded_only: bool = False,
) -> InitialMarket:
    """Every market segment and every incumbent, in data-file order, as of `turn`.

    `home` (M9): the home region; other regions get markets and the incumbents listed there
    (19.5). None (migration 0008, older saves): v1's markets and incumbents only.
    `founded_only` (M72, ruling 7; a new game): only companies founded by `turn`; the rest are
    founded in their months (tst.sim.rivals.launches.incumbent_arrivals)."""
    markets = tuple(
        MarketSegment(cat.key, m.segment, addressable_at(data, cat.key, m.segment, turn))
        for cat in data.categories
        for m in cat.markets
    )
    demand = {(m.category, m.segment): m.addressable for m in markets}
    regional: list[RegionalMarket] = []
    if home is not None and data.region_markets:
        regional = [
            RegionalMarket(
                cat.key,
                m.segment,
                region,
                regional_addressable_at(data, cat.key, m.segment, region, home, turn),
            )
            for cat in data.categories
            for m in cat.markets
            for region in data.region_keys
            if region != home
        ]
    regional_demand = {(m.category, m.segment, m.region): m.addressable for m in regional}
    companies: list[CompanyState] = []
    products: list[Product] = []
    segments: list[ProductSegment] = []
    launches: list[ProductRegion] = []
    abroad: list[RegionalSegment] = []
    product_id = first_product_id
    incumbents = data.incumbents
    if home is None:  # v1's incumbents: none that list their own regions
        incumbents = tuple(  # M42: a pharma rival (no products) is a new game's only
            inc
            for inc in incumbents
            if inc.products and all(p.regions is None for p in inc.products)
        )
    if turn >= start_turn_of(START_2008):  # M50b (60.6): the 2000 world's own companies
        incumbents = tuple(inc for inc in incumbents if not inc.history_only)
    # M50c (60.10): the 1995 world's own companies (Netscape) only in a world begun before them
    incumbents = tuple(
        inc
        for inc in incumbents
        if inc.world_before is None or turn < start_turn_of(inc.world_before)
    )
    if founded_only:
        incumbents = tuple(inc for inc in incumbents if inc.founded_turn <= turn)
    for offset, inc in enumerate(incumbents):
        company_id = first_company_id + offset
        index = data.incumbents.index(inc)
        companies.append(
            CompanyState(
                id=company_id,
                name=inc.name,
                is_player=False,
                stage=inc.stage,
                founded_turn=inc.founded_turn,
                rival_key=(INCUMBENT_KEY, index) if incumbent_blocks else (),
            )
        )
        if incumbent_blocks:  # ADR-0013 amendment (M12a): ids by position in the data
            product_id = INCUMBENT_PRODUCT_IDS_FROM + index * INCUMBENT_PRODUCT_BLOCK
        for spec in inc.products:
            if not pending_launch(spec, turn):  # M50: a later launch joins in its month
                built = incumbent_product(
                    data,
                    spec,
                    company_id,
                    product_id,
                    turn,
                    home,
                    bool(regional),
                    demand,
                    regional_demand,
                    early_scale(spec, turn),
                )
                products.append(built.product)
                segments += built.segments
                launches += built.regions
                abroad += built.abroad
            product_id += 1
    return InitialMarket(
        companies=tuple(companies),
        products=tuple(products),
        product_segments=tuple(sorted(segments, key=lambda s: (s.product_id, s.segment))),
        markets=tuple(sorted(markets, key=lambda m: (m.category, m.segment))),
        next_product_id=first_product_id if incumbent_blocks else product_id,
        regional_markets=tuple(sorted(regional, key=lambda m: (m.category, m.segment, m.region))),
        product_regions=tuple(sorted(launches, key=lambda r: (r.product_id, r.region))),
        regional_segments=tuple(sorted(abroad, key=lambda s: (s.product_id, s.region, s.segment))),
    )
