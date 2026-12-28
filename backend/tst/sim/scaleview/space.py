"""Scale previews of space (docs/formulas.md 72.2, M78): a launch vehicle with its own pads, and a
constellation.

A **constellation** is played with the engine's own months (`space.constellation.month`,
`space.services`) on today's terms: licences are taken as granted, no launch fails, and time
passes for the satellites (they age and are replaced) while prices stay as they are. A **launch
vehicle** sells launches as a rival's line of its quality would, at most what its pads fly.
"""

from __future__ import annotations

from dataclasses import replace
from functools import lru_cache
from typing import TYPE_CHECKING

from tst.sim.calendar import MONTHS_PER_YEAR
from tst.sim.data_models import Balance, GameData
from tst.sim.errors import SpaceRuleError
from tst.sim.facilities import lifecycle
from tst.sim.facilities.compute import home_region_of
from tst.sim.ledger import CASH, PPE
from tst.sim.rng import RngFactory
from tst.sim.scaleview import market
from tst.sim.scaleview.plants import staff_cents
from tst.sim.scaleview.preview import Project, Smaller, short_money
from tst.sim.space import actions as sa
from tst.sim.space import constellation as con
from tst.sim.space import launch, services
from tst.sim.space.config import ReuseLevel
from tst.sim.space.models import Constellation, LaunchSpec, Licence
from tst.sim.state import GameState

if TYPE_CHECKING:
    from tst.sim.platforms.phase import Effects
    from tst.sim.products.phases import MarketOutcome


@lru_cache(maxsize=1)
def _seed() -> RngFactory:
    return RngFactory(0)


def _nothing_fails(balance: Balance) -> Balance:
    none = {"new_rate": 0.0, "floor": 0.0}
    failure = balance.space.failure.model_copy(update=none)
    return balance.model_copy(
        update={"space": balance.space.model_copy(update={"failure": failure})}
    )


def _older(c: Constellation) -> Constellation:
    """The constellation a month on, seen from the same month: its satellites a month older."""
    return replace(
        c,
        cohorts=tuple(
            replace(x, launch_turn=x.launch_turn - 1, retire_turn=x.retire_turn - 1)
            for x in c.cohorts
        ),
    )


def constellation(
    state: GameState, action: sa.PlanConstellation, balance: Balance, data: GameData
) -> Project:
    """The plan's own months, with its line selling wherever its shells reach."""
    company = state.player.id
    home = home_region_of(state, balance, data)
    sb = balance.space
    cb = sb.constellation
    founder = state.founder_of(company)
    if founder is None:
        raise SpaceRuleError("only the founder plans constellations")
    ready = state.evolve(space=replace(state.space, constellations=()))
    planned = sa.plan_constellation(ready, action, balance, data).state
    c = planned.space.constellations[-1]
    product = state.product(action.product_id)
    assert product is not None  # plan_constellation has checked it
    broadband = c.kind == "broadband"
    reached = [r for shell in cb.shells[: c.shells] for r in shell.regions]
    on_sale = [home, *(x.region for x in state.product_regions if x.product_id == product.id)]
    regions = tuple(dict.fromkeys(reached if broadband else on_sale))
    if not regions:
        raise SpaceRuleError("its shells reach nobody")
    line = market.with_line(
        planned.evolve(
            products=tuple(
                replace(p, status="live") if p.id == product.id else p for p in planned.products
            )
        ),
        company,
        product.category,
        regions,
        home,
        balance,
        data,
    )
    have = {(x.company_id, x.region) for x in planned.space.licences if x.status == "granted"}
    missing = [r for r in regions if broadband and (company, r) not in have]
    granted = tuple(
        Licence(company_id=company, region=r, applied_turn=state.turn, status="granted")
        for r in missing
    )
    kept = tuple(
        x for x in planned.space.licences if not (x.company_id == company and x.region in missing)
    )
    start = line.state.evolve(space=replace(planned.space, licences=(*kept, *granted)))
    calm = _nothing_fails(balance)
    capital: list[float] = []
    running: list[float] = []
    came: list[float] = []
    subs: list[float] = []

    def effects(s: GameState) -> Effects | None:
        return services.effects(None, s, balance, data)

    def settle(s: GameState, month: MarketOutcome) -> GameState:
        flows = {(k[0], k[-1]): v for k, v in month.flows.items() if k[0] == product.id}
        s, _, net = services.books(s, flows, balance, data)
        s = services.trim_to_capacity(s, balance, data)
        s, entries, _, _, _ = con.month(s, _seed(), calm, data, net, {})
        spent = -sum(x.amount for e in entries for x in e.lines if x.account == CASH)
        assets = sum(
            x.amount for e in entries for x in e.lines if x.account == PPE and x.amount > 0
        )
        first = len(capital) < c.life_months - cb.replace_ahead_months
        capital.append(float(assets) if first else 0.0)
        running.append(float(spent - (assets if first else 0)))
        came.append(float(net.get(product.id, 0)))
        subs.append(market.customers(s, product.id))
        aged = tuple(_older(x) for x in s.space.constellations)
        return s.evolve(space=replace(s.space, constellations=aged))

    months = balance.scaleview.preview.horizon_months
    market.play(start, months, balance, data, effects, settle, 0.0)
    fee = float(sb.licence.fee_cents * len(missing))
    capital[0] += fee
    total = c.shells * cb.shell_sats
    price, payload = launch.bought_price_cents(state, balance, data)
    room = max(1, int(payload // c.mass_kg))
    aboard = min(room, c.build_per_month)  # a flight goes as soon as satellites wait
    # money-exact: estimate: a preview only shown, never posted
    each = con.satellite_cents(state, c, balance, data) * sb.satellite.bought_mult + price / aboard
    each *= 1 + (sb.failure.premium_rate if c.insured else 0.0)
    replacing = total * each / c.life_months
    grounds = cb.ground_station_cents * max(1, len(regions) if broadband else 1)
    fixed = grounds + replacing + product.marketing_budget_cents
    # what a subscriber leaves: its price less hosting and its terminal, as the played months had it
    tail = slice(-MONTHS_PER_YEAR, None)
    served = sum(subs[tail])
    margin = sum(came[tail]) / served if served > 0 else 0.0
    unit = "subscribers" if broadband else "customers"
    limit = (
        total * c.mass_kg * sb.satellite.gbps_per_kg * cb.subs_per_gbps
        if broadband
        else market.market_size(line.state)
    )
    first_shell = ", ".join(data.region(r).label for r in cb.shells[0].regions)
    names = ", ".join(data.region(r).label for r in regions)
    smaller = []
    if c.shells > 1:
        smaller.append(
            Smaller(
                "one_shell",
                "Start with one shell",
                f"{cb.shell_sats} satellites open {first_shell}.",
            )
        )
    if broadband:
        smaller.append(
            Smaller(
                "eo",
                "Start with Earth observation",
                f"An imaging constellation sells from {cb.eo_min_satellites} satellites, and needs "
                "no landing rights.",
            )
        )
    return Project(
        kind="constellation",
        title=f"{c.name}: {total:,} satellites",
        unit=unit,
        fixed_cents=fixed,
        margin_cents=margin,
        limit=limit,
        limit_label="all its satellites can serve" if broadband else "everyone who buys imagery",
        expected=min(limit, max(subs, default=0.0)),
        capex_cents=round(sum(capital)),
        flows=tuple(
            (k, r + product.marketing_budget_cents, m)
            for k, r, m in zip(capital, running, came, strict=True)
        ),
        assumptions=(
            f"A satellite costs about {short_money(each)} built and launched, and is replaced "
            f"every {c.life_months / 12:.0f} years.",
            f"Each launch carries {aboard} of the {room} it has room for"
            + ("." if aboard == room else ": build more a month to fill them."),
            f"It sells in {names}, with every licence granted at once; some regulators take "
            "years or refuse.",
            f"Ground stations cost {short_money(grounds)} a month, and replacements "
            f"{short_money(replacing)} a month in time.",
            f"{product.name} at its own prices, with today's rivals. No launch fails.",
        ),
        smaller=tuple(smaller),
    )


def launch_vehicle(
    state: GameState,
    company: int,
    payload_kg: float,
    reuse: ReuseLevel,
    region: str,
    pads: int,
    balance: Balance,
    data: GameData,
) -> Project:
    """A vehicle design and the launch site that flies it."""
    sb = balance.space
    kind = balance.facility.kinds[sb.site_kind]
    if region not in sb.site_regions:
        raise SpaceRuleError("there is no launch range there")
    lo, hi = sb.vehicle.payload_kg.lo, sb.vehicle.payload_kg.hi
    if not lo <= payload_kg <= hi:
        raise SpaceRuleError(f"a design lifts {lo:,.0f}-{hi:,.0f} kg")
    home = home_region_of(state, balance, data)
    mine = [p for p in state.company_products(company) if p.category == sb.launch]
    sold_in = {x.region for x in state.product_regions if x.product_id in {p.id for p in mine}}
    regions = tuple(dict.fromkeys((home, *sorted(sold_in))))
    line = market.with_line(state, company, sb.launch, regions, home, balance, data)
    # sold as a rival's line would be: an own line without live, staffed pads can sell nothing
    seller = next((p.company_id for p in line.state.products if p.company_id != company), None)
    if seller is None:
        raise SpaceRuleError("nobody sells launches yet")
    probe = replace(line.product, company_id=seller)
    start = line.state.evolve(
        products=tuple(probe if p.id == probe.id else p for p in line.state.products)
    )
    old = state.space.spec(line.product.id)
    spec = LaunchSpec(
        product_id=line.product.id,
        company_id=company,
        payload_kg=payload_kg,
        reuse=reuse,
        flights=old.flights if old is not None else 0,
    )
    level = launch.capable_level(state, spec, company, balance)
    q = lifecycle.quote(state, company, sb.site_kind, region, pads, balance, data)
    limit = pads * sb.reuse[level].pad_rate
    flown: list[float] = []
    income: list[float] = []
    wins: list[float] = []

    def settle(s: GameState, month: MarketOutcome) -> GameState:
        units = [(v.units, k[-1]) for k, v in month.flows.items() if k[0] == probe.id]
        units += [(n, k[-1]) for k, n in month.regional_units.items() if k[0] == probe.id]
        prices = {x.segment: x.price_cents or 0 for x in s.segments_of(probe.id)}
        n = sum(u for u, _ in units)
        flown.append(n)
        wins.append(sum(v.new for k, v in month.flows.items() if k[0] == probe.id))
        income.append(sum(u * prices.get(seg, 0) for u, seg in units))
        return s

    def no_effects(_: GameState) -> Effects | None:
        return None

    horizon = balance.scaleview.preview.horizon_months
    market.play(start, horizon - q.build_months, balance, data, no_effects, settle, 0.0)
    people, pay = market.sellers(sb.launch, max(wins, default=0.0), balance, data)
    fixed = float(
        kind.fixed_opex_cents
        + staff_cents(sb.site_kind, pads, balance, data)
        + probe.marketing_budget_cents
        + pay
    )
    flights = float(spec.flights)
    flows: list[tuple[float, float, float]] = []
    left = q.capex_cents
    for i in range(q.build_months):
        part = left // (q.build_months - i)
        left -= part
        flows.append((float(part), 0.0, 0.0))
    for n, cents in zip(flown, income, strict=True):
        share = min(1.0, limit / n) if n > 0 else 0.0
        cost = launch.flight_cost(payload_kg, probe.quality, round(flights), level, balance)
        fly = n * share
        # money-exact: estimate: a preview only shown, never posted
        flows.append((0.0, fixed + fly * (cost.flight_cents + kind.variable_cents), cents * share))
        flights += fly
    settled = launch.flight_cost(payload_kg, probe.quality, round(flights), level, balance)
    each = settled.flight_cents + kind.variable_cents
    total = sum(flown)
    price = sum(income) / total if total > 0 else 0.0
    expected = min(limit, max(flown, default=0.0))
    smallest = min(kind.sizes or (pads,))
    bought, _ = launch.bought_price_cents(state, balance, data)
    smaller = [
        Smaller(
            "buy_launches",
            "Buy launches",
            f"No capital: a bought launch costs {short_money(bought)} today.",
        )
    ]
    if pads > smallest:
        smaller.append(Smaller("smallest", "Start with one pad", f"{smallest} pad."))
    return Project(
        kind="launch_vehicle",
        title=f"A {payload_kg:,.0f} kg launch vehicle, {pads} pad{'s' if pads != 1 else ''}",
        unit="launches a year",
        fixed_cents=fixed,
        # money-exact: estimate: a preview only shown, never posted
        margin_cents=(price - each) / 12,
        limit=limit * 12,
        limit_label="what its pads can fly",
        expected=expected * 12,
        capex_cents=q.capex_cents,
        flows=tuple(flows),
        assumptions=(
            f"A launch sells for {short_money(price)} and costs {short_money(each)} to fly "
            f"({sb.reuse[level].label.lower()}).",
            f"The site costs {short_money(fixed)} a month to keep open: staff, marketing and "
            f"{people} salespeople.",
            "You have no launch line yet: this assumes one as good as the average on sale."
            if line.new
            else f"{line.product.name} as it is today.",
            "Early flights of a new vehicle often fail, and a failure grounds it for months: "
            "neither is counted here.",
        ),
        smaller=tuple(smaller),
    )
