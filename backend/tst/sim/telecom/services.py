"""Where the player's telecom lines can sell (docs/formulas.md 62.1-62.4), read before the markets
through M31's `Effects`, for the player's own lines only (rivals' lines follow the engine and, to
2025, the history; an operator the player acquires keeps the network its data gives it, a
follow-up):

- **Mobile:** it reaches (72.1, M78: `Effects.reach_share`, the share of buyers it can serve) the
  people its network covers in the region (none without spectrum; an MVNO's host carries it where
  its own network does not, tst.sim.telecom.mvno; a direct-to-device satellite partner adds
  `satellite.partner_coverage` from its opening); appeal x `(capacity / demand) ** congestion_k`
  when its own network is over capacity, x `regulation.zero_rating_appeal` for a zero-rating line
  where no net-neutrality rule is in force; its generations add feature points. Phase 9 trims
  customers to the people it reaches.
- **Fixed broadband:** it reaches the share of the region's households its fibre passes; phase 9
  trims subscribers to `fibre.max_take_up` of homes passed.
- **Wholesale:** sells only where the company has spare capacity (mobile, fibre and subsea
  cables); phase 9 trims contracts to it.

After the markets (`books`): a satellite partner keeps `satellite.partner_fee_share` of a mobile
line's revenue in the regions its coverage comes from (5000), and an MVNO's host is paid the
wholesale rate for the customers it carries (5000).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Final

from simcore.kernel import dmath
from simcore.kernel.money import exact

from tst.sim.data_models import Balance, GameData
from tst.sim.facilities.compute import home_region_of
from tst.sim.geo.formulas import cost_ratio
from tst.sim.geo.models import RegionalSegment
from tst.sim.ledger import CASH, COGS, LedgerEntry
from tst.sim.platforms.phase import Effects
from tst.sim.products.models import SELLING, Product, ProductSegment
from tst.sim.state import GameState, with_segments
from tst.sim.telecom import mvno
from tst.sim.telecom import networks as nw
from tst.sim.telecom.data import TINY, file, is_service, is_telecom_rival

OFF: Final = 0.0  # tunable-exempt: a closed market's appeal multiplier


def own_lines(state: GameState, balance: Balance, data: GameData) -> list[Product]:
    """The player's selling telecom service lines that its own networks serve."""
    players = {c.id for c in state.companies if c.is_player}
    out = []
    for p in state.products:
        if p.company_id not in players or p.status not in SELLING or not is_service(p, balance):
            continue
        company = state.company(p.company_id)
        if company is not None and is_telecom_rival(company, data):
            continue  # an acquired operator keeps its data network (follow-up)
        out.append(p)
    return out


def _keys(region: str, home: str) -> tuple[str, ...]:
    return (region, "") if region == home else (region,)


def customers_by_region(state: GameState, product: Product, home: str) -> dict[str, float]:
    out: dict[str, float] = {}
    for s in state.segments_of(product.id):
        out[home] = out.get(home, 0.0) + s.customers
    for rs in state.regional_segments_of(product.id):
        out[rs.region] = out.get(rs.region, 0.0) + rs.customers
    return out


def company_customers(
    state: GameState, company_id: int, category: str, home: str
) -> dict[str, float]:
    out: dict[str, float] = {}
    for p in state.products:
        if p.company_id != company_id or p.category != category or p.status not in SELLING:
            continue
        for r, v in customers_by_region(state, p, home).items():
            out[r] = out.get(r, 0.0) + v
    return out


def neutrality_in_force(state: GameState, region: str, data: GameData) -> bool:
    """A net-neutrality rule is in force in any of the region's areas."""
    return any(n.region == region and n.in_force(state.turn) for n in file(data).neutrality)


def satellite_open(state: GameState, data: GameData) -> bool:
    """Direct-to-device has opened (space.yaml's d2d.open): a partner can carry phones."""
    return data.space is not None and state.turn >= data.space.d2d.open_turn


@dataclass(frozen=True, slots=True)
class Cover:
    """Who a mobile line reaches in a region, as shares of its people: on the company's own
    network, on an MVNO host's, and through a satellite partner."""

    own: float
    hosted: float
    partner: float

    @property
    def total(self) -> float:
        return self.own + self.hosted + self.partner

    @property
    def partner_share(self) -> float:
        return self.partner / self.total if self.total > TINY else 0.0

    @property
    def hosted_share(self) -> float:
        return self.hosted / self.total if self.total > TINY else 0.0


def mobile_cover(
    state: GameState,
    product: Product,
    region: str,
    net: nw.RegionNetwork,
    balance: Balance,
    data: GameData,
) -> Cover:
    setting = state.telecom.setting(product.id)
    on_host = mvno.hosted(state, product.company_id, region, net.coverage, balance)
    ground = net.coverage + on_host
    partner = 0.0
    if setting is not None and setting.satellite_partner and satellite_open(state, data):
        partner = min(balance.telecom.satellite.partner_coverage, max(0.0, 1.0 - ground))
    return Cover(net.coverage, on_host, partner)


def own_traffic_share(
    state: GameState, company_id: int, region: str, net: nw.RegionNetwork, balance: Balance
) -> float:
    """The part of the company's mobile traffic there its own network carries (not a host's)."""
    on_host = mvno.hosted(state, company_id, region, net.coverage, balance)
    return 1.0 - mvno.hosted_share(net.coverage, on_host)


def spare_gb(
    state: GameState,
    company_id: int,
    region: str,
    net: nw.RegionNetwork,
    balance: Balance,
    data: GameData,
    home: str,
) -> float:
    """Capacity left for wholesale in a region: mobile and fibre capacity over the company's
    own subscribers' traffic, plus its subsea cables landing there."""
    tb = balance.telecom
    traffic = nw.traffic_gb(state, balance, data)
    mobile = company_customers(state, company_id, tb.mobile, home).get(region, 0.0)
    mobile *= own_traffic_share(state, company_id, region, net, balance)
    fixed = company_customers(state, company_id, tb.fixed, home).get(region, 0.0)
    spare = max(0.0, net.capacity_gb - mobile * traffic)
    spare += max(0.0, net.fibre_gb - fixed * traffic * tb.capacity.fixed_gb_mult)
    return spare + net.cable_gb


def effects(
    base: Effects | None, state: GameState, balance: Balance, data: GameData
) -> Effects | None:
    """The effects so far with the player's telecom lines' gates (module docstring)."""
    lines = own_lines(state, balance, data)
    if not lines:
        return base
    tb = balance.telecom
    home = home_region_of(state, balance, data)
    regions = data.region_keys
    appeal: dict[tuple[int, str], float] = {}
    bonus: dict[tuple[int, str], float] = {}
    reach: dict[tuple[int, str], float] = {}  # M78 (72.1)
    nets: dict[tuple[int, str], nw.RegionNetwork] = {}
    traffic = nw.traffic_gb(state, balance, data)
    contract = nw.contract_gb(state, balance, data)

    def net_of(company_id: int, region: str) -> nw.RegionNetwork:
        key = (company_id, region)
        if key not in nets:
            nets[key] = nw.network(state, company_id, region, balance, data)
        return nets[key]

    for p in lines:
        setting = state.telecom.setting(p.id)
        for r in regions:
            net = net_of(p.company_id, r)
            if p.category == tb.mobile:
                cover = mobile_cover(state, p, r, net, balance, data)
                demand = (
                    company_customers(state, p.company_id, tb.mobile, home).get(r, 0.0)
                    * own_traffic_share(state, p.company_id, r, net, balance)
                    * traffic
                )
                # 72.1: a buyer who travels past the network's edge values it less
                m = 1.0 - balance.scaleview.roaming * (1.0 - min(1.0, cover.total))
                if net.coverage > TINY and demand > net.capacity_gb + TINY:
                    m *= (
                        dmath.pow(net.capacity_gb / demand, tb.capacity.congestion_k)
                        if net.capacity_gb > TINY
                        else OFF
                    )
                if (
                    setting is not None
                    and setting.zero_rating
                    and not neutrality_in_force(state, r, data)
                ):
                    m *= tb.regulation.zero_rating_appeal
                points = nw.feature_points(net, balance, data)
                if cover.hosted > TINY:
                    h = mvno.hosted_share(cover.own, cover.hosted)
                    # the host's customers feel no congestion of ours, and we wait behind them
                    m = m * (1.0 - h) + h * balance.scaleview.mvno.appeal
                    points = points * (1.0 - h) + h * mvno.host_points(state, r, balance, data)
                for k in _keys(r, home):
                    if m != 1.0:
                        appeal[(p.id, k)] = m
                    if cover.total < 1.0:
                        reach[(p.id, k)] = cover.total
                    if points:
                        bonus[(p.id, k)] = points
            elif p.category == tb.fixed:
                households = nw.households(state, r, balance, data)
                passed = min(1.0, net.homes_passed / households) if households > TINY else OFF
                for k in _keys(r, home):
                    if passed != 1.0:
                        reach[(p.id, k)] = passed
            else:
                room = spare_gb(state, p.company_id, r, net, balance, data, home) / contract
                m = OFF if room <= TINY else 1.0
                for k in _keys(r, home):
                    if m != 1.0:
                        appeal[(p.id, k)] = m
    if not appeal and not bonus and not reach:
        return base
    b = base if base is not None else Effects()
    merged_appeal = dict(b.appeal_mult)
    for key, v in appeal.items():
        merged_appeal[key] = merged_appeal.get(key, 1.0) * v
    merged_bonus = dict(b.feature_bonus)
    for key, v in bonus.items():
        merged_bonus[key] = merged_bonus.get(key, 0.0) + v
    merged_reach = dict(b.reach_share)
    for key, v in reach.items():
        merged_reach[key] = merged_reach.get(key, 1.0) * v
    return replace(
        b, appeal_mult=merged_appeal, feature_bonus=merged_bonus, reach_share=merged_reach
    )


def _trim_mobile(
    state: GameState, p: Product, home: str, balance: Balance, data: GameData
) -> tuple[list[ProductSegment], list[RegionalSegment]]:
    """A mobile line's customers are at most the people it reaches in each segment."""
    limits: dict[str, float] = {}

    def reach(region: str) -> float:
        if region not in limits:
            net = nw.network(state, p.company_id, region, balance, data)
            limits[region] = min(1.0, mobile_cover(state, p, region, net, balance, data).total)
        return limits[region]

    rows = []
    for s in state.segments_of(p.id):
        market = state.market(p.category, s.segment)
        if market is not None and s.customers > (cap := market.addressable * reach(home)) + TINY:
            rows.append(replace(s, customers=cap))
    regional = []
    for rs in state.regional_segments_of(p.id):
        there = state.regional_market(p.category, rs.segment, rs.region)
        if there is None:
            continue
        cap = there.addressable * reach(rs.region)
        if rs.customers > cap + TINY:
            regional.append(replace(rs, customers=cap))
    return rows, regional


def trim_to_capacity(state: GameState, balance: Balance, data: GameData) -> GameState:
    """Phase 9: mobile customers to the people the line reaches, a segment at a time (72.1, M78);
    fixed subscribers to `max_take_up` of homes passed and wholesale contracts to spare capacity,
    by region (the home segment and the regional ones scaled alike)."""
    lines = own_lines(state, balance, data)
    if not lines:
        return state
    tb = balance.telecom
    home = home_region_of(state, balance, data)
    contract = nw.contract_gb(state, balance, data)
    rows = []
    regional = []
    for p in lines:
        if p.category == tb.mobile:
            more, more_regional = _trim_mobile(state, p, home, balance, data)
            rows += more
            regional += more_regional
            continue
        have = customers_by_region(state, p, home)
        for r, n in have.items():
            if n <= TINY:
                continue
            net = nw.network(state, p.company_id, r, balance, data)
            if p.category == tb.fixed:
                room = net.homes_passed * tb.fibre.max_take_up
            else:
                room = spare_gb(state, p.company_id, r, net, balance, data, home) / contract
            if n <= room + TINY:
                continue
            f = room / n if n > TINY else 0.0
            if r == home:
                rows += [replace(s, customers=s.customers * f) for s in state.segments_of(p.id)]
            regional += [
                replace(rs, customers=rs.customers * f)
                for rs in state.regional_segments_of(p.id)
                if rs.region == r
            ]
    if not rows and not regional:
        return state
    return with_segments(state, rows, regional)


def books(
    state: GameState, balance: Balance, data: GameData
) -> tuple[list[LedgerEntry], dict[tuple[int, str], int]]:
    """What a mobile line pays a satellite partner and an MVNO host (module docstring); and each of
    the player's service lines' revenue by (company, region) this month, less those and
    subscribers' hosting (the network's cash flow, target 3)."""
    tb = balance.telecom
    home = home_region_of(state, balance, data)
    entries: list[LedgerEntry] = []
    revenue: dict[tuple[int, str], int] = {}
    for p in own_lines(state, balance, data):
        category = data.category(p.category)
        partner_cents = 0
        host_cents = 0
        rows: list[tuple[str, str, int | None, float]] = [
            (home, s.segment, s.price_cents, s.customers) for s in state.segments_of(p.id)
        ] + [
            (rs.region, rs.segment, rs.price_cents, rs.customers)
            for rs in state.regional_segments_of(p.id)
        ]
        for region, segment, price, customers in rows:
            cents = round(exact(price or 0) * exact(customers))
            hosting = round(
                exact(customers)
                * category.market(segment).hosting_cents
                * cost_ratio(region, home, data, p.category)
            )
            fee = 0
            wholesale = 0
            if p.category == tb.mobile and cents > 0:
                net = nw.network(state, p.company_id, region, balance, data)
                cover = mobile_cover(state, p, region, net, balance, data)
                if cover.partner > TINY:
                    fee = round(
                        exact(cents)
                        * exact(cover.partner_share)
                        * exact(tb.satellite.partner_fee_share)
                    )
                if cover.hosted > TINY:
                    wholesale = round(
                        exact(customers)
                        * exact(cover.hosted_share)
                        * mvno.wholesale_cents(state, region, home, segment, balance, data)
                    )
            partner_cents += fee
            host_cents += wholesale
            key = (p.company_id, region)
            revenue[key] = revenue.get(key, 0) + cents - hosting - fee - wholesale
        if partner_cents > 0:
            entries.append(
                LedgerEntry.transfer(
                    turn=state.turn,
                    entity_id=p.company_id,
                    memo=f"Satellite partner's share: {p.name}",
                    debit=COGS,
                    credit=CASH,
                    amount=partner_cents,
                )
            )
        if host_cents > 0:
            entries.append(
                LedgerEntry.transfer(
                    turn=state.turn,
                    entity_id=p.company_id,
                    memo=f"Wholesale network access: {p.name}",
                    debit=COGS,
                    credit=CASH,
                    amount=host_cents,
                )
            )
    return entries, revenue
