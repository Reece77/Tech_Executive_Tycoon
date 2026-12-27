"""Scale previews of plants (docs/formulas.md 72.2, M78): fabs, refining plants, battery cells,
power, assembly and vehicle plants, data centres, drug plants and robotaxi depots.

A plant's capacity is the most it can sell, so its scale is the use at which it breaks even:
running costs a month / what a unit leaves at today's price. Prices, inputs and energy stay at
this month's; a fab's or cell plant's yield is learnt at the reference skill; the hidden overrun
of a build is not known and is said so. Depreciation is not counted: the capital is, when it is
paid.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Final

from simcore.kernel import dmath

from tst.sim.actions.hardware import manufacturing_fee_cents
from tst.sim.automation.limits import salary_month
from tst.sim.data_models import Balance, GameData
from tst.sim.errors import ScalePreviewError
from tst.sim.fabs import actions as fab_actions
from tst.sim.fabs import market as fm
from tst.sim.fabs import plants as fab_plants
from tst.sim.fabs.models import Fab
from tst.sim.facilities import compute, lifecycle
from tst.sim.facilities import formulas as ff
from tst.sim.hardware import formulas as hf
from tst.sim.pharma import data as pd
from tst.sim.pharma.demand import KINDS
from tst.sim.power import grid
from tst.sim.power import plants as power_plants
from tst.sim.refining import goods as rg
from tst.sim.refining.plants import power_index
from tst.sim.refining.quote import estimate
from tst.sim.robotics import robotaxi
from tst.sim.robotics.data import file as robotics_file
from tst.sim.robotics.data import year_at
from tst.sim.scaleview.preview import Project, Smaller, short_money
from tst.sim.state import GameState
from tst.sim.vehicles import cells
from tst.sim.vehicles.config import interp
from tst.sim.vehicles.data import file as vehicles_file

MONTHS: Final = 12
CENTS: Final = 100  # tunable-exempt: dollars to cents
PERCENT: Final = 100
OVERRUN = "The build may cost more than quoted; nobody knows by how much yet."


def staff_cents(kind_key: str, capacity: float, balance: Balance, data: GameData) -> int:
    """A month's pay of the people a facility of this size needs, at the market's mid band."""
    kind = balance.facility.kinds[kind_key]
    need = ff.staff_needed(round(capacity), kind.staff_per)
    roles = kind.staff_roles
    return need * round(sum(salary_month(r, balance, data) for r in roles) / len(roles))


def works(
    kind: str,
    title: str,
    unit: str,
    capacity: float,
    capex_cents: int,
    build_months: int,
    fixed_cents: float,
    price_cents: float,
    cost_cents: float,
    use: Callable[[int], float],
    expected: float | None,
    assumptions: tuple[str, ...],
    balance: Balance,
    *,
    limit_label: str = "all it can make",
    smaller: tuple[Smaller, ...] = (),
) -> Project:
    """A plant's months: its capital in equal parts while it is built, then `use(months live)` of
    its capacity sold at `price_cents` a unit costing `cost_cents`."""
    flows = []
    last = capex_cents
    for i in range(balance.scaleview.preview.horizon_months):
        if i < build_months:
            part = last // (build_months - i)
            last -= part
            flows.append((float(part), 0.0, 0.0))
            continue
        units = capacity * use(i - build_months)
        flows.append((0.0, fixed_cents + units * cost_cents, units * price_cents))
    return Project(
        kind=kind,
        title=title,
        unit=unit,
        fixed_cents=fixed_cents,
        margin_cents=price_cents - cost_cents,
        limit=capacity,
        limit_label=limit_label,
        expected=expected,
        capex_cents=capex_cents,
        flows=tuple(flows),
        assumptions=assumptions,
        smaller=smaller,
    )


def _each(unit: str, price: float, cost: float, fixed: float) -> str:
    return (
        f"Each {unit} sells for {short_money(price)} and costs {short_money(cost)} to make; "
        f"running the plant costs {short_money(fixed)} a month on top, staff included."
    )


def _learning(start: float, mature: float, learn: float) -> Callable[[int], float]:
    """Yield over mature yield, `months` after a plant goes live, at the reference skill (38.2)."""

    def at(months: int) -> float:
        got = mature - (mature - start) * float(dmath.pow(1 - learn, months))
        return got / mature

    return at


def fab(
    state: GameState,
    company: int,
    node: str,
    region: str,
    capacity: int,
    balance: Balance,
    data: GameData,
    *,
    duv: bool = False,
    country: str | None = None,
    own_tools: bool = False,
    prepay: bool = False,
) -> Project:
    """A fab selling every start it can as foundry slots (38.2)."""
    q = fab_actions.quote(
        state,
        company,
        node,
        region,
        capacity,
        balance,
        data,
        duv=duv,
        country=country,
        own_tools=own_tools,
        prepay=prepay,
    )
    fb = balance.fab
    probe = Fab(0, company, node, q.capex_cents, q.build_months, duv=duv)
    if fm.public_arrival(state, node, balance, data) is not None:
        price = fm.slot_price_cents(state, node, balance, data)
    else:  # an unarrived node's public plan (ADR-0007), never its drawn price
        wafer = fm.planning_economics(state, node, balance, data)[1]
        price = wafer * fm.price_factor(state, balance, data) * fb.slot.discount
    nf = fm.nodes_file(data).node_keys()
    mwh = fb.power_mwh.base + fb.power_mwh.per_generation * nf.index(node)
    power = mwh * balance.refining.power_cents_per_mwh * power_index(state, region, balance, data)
    cost = fab_plants.materials_cents(state, probe, balance, data, public=True) + power
    kind = fab_plants.fab_kind(balance)
    fixed = q.capex_cents * fb.fixed_share / MONTHS + staff_cents(kind, capacity, balance, data)
    skill = (
        ff.reliability(
            1.0,
            fb.yield_.skill_ref,
            balance.facility.reliability_floor,
            balance.facility.reliability_skill,
        )
        / PERCENT
    )
    short = fm.allocation_factor(state, balance, data) < 1
    take = 1.0 if short else fb.slot.take * skill
    start = fb.yield_.start_leading if q.euv else fb.yield_.start_mature
    learnt = _learning(start, fb.yield_.mature, fb.yield_.learn)
    label = fab_plants.node_label(data, node)
    months = max(1, q.ready_turn - state.turn)
    smallest = min(balance.facility.kinds[kind].sizes or (capacity,))
    smaller = [
        Smaller(
            "wafer_contract",
            "Have a foundry make your wafers",
            f"No capital: a foundry sells you wafers at this node at the market's "
            f"{short_money(price / fb.slot.discount)} each.",
        )
    ]
    if capacity > smallest:
        smaller.append(
            Smaller("smallest", "Start with the smallest fab", f"{smallest:,} starts a month.")
        )
    return works(
        "fab",
        f"A {label} fab, {capacity:,} wafer starts a month",
        "wafer starts a month",
        float(capacity),
        q.capex_cents,
        months,
        fixed,
        price,
        cost,
        lambda k: 1.0 if short else take * learnt(k),
        capacity * take,
        (
            _each("wafer start", price, cost, fixed),
            "Wafers are short, so foundry customers take every start it can make."
            if short
            else f"Foundry customers take about {take:.0%} of its starts once its yield is mature.",
            "Prices, materials and energy stay at this month's. A node's wafers get cheaper as "
            "newer ones arrive.",
            OVERRUN,
        ),
        balance,
        smaller=tuple(smaller),
    )


def refinery(
    state: GameState,
    company: int,
    recipe: str,
    region: str,
    capacity: int,
    balance: Balance,
    data: GameData,
) -> Project:
    """A refining plant selling its output at the market's price (36.1)."""
    if recipe not in balance.refining.recipes:
        raise ScalePreviewError(f"unknown recipe {recipe!r}")
    r = balance.refining.recipes[recipe]
    kind = balance.facility.kinds[r.kind]
    q = lifecycle.quote(state, company, r.kind, region, capacity, balance, data)
    e = estimate(state, company, recipe, region, balance, data, capacity)
    out = capacity * r.per_capacity_unit * e.yield_ / r.yield_ / MONTHS
    cost = e.input_cents + e.power_cents + e.other_cents
    fixed = capacity * r.fixed_cents / MONTHS + staff_cents(r.kind, capacity, balance, data)
    good = r.output_good.replace("_", " ")
    ramp = max(1, r.ramp_months)
    smallest = min(kind.sizes or (capacity,))
    return works(
        "refinery",
        f"{kind.label}, {capacity:,} {kind.unit}",
        f"units of {good} a month",
        out,
        q.capex_cents,
        q.build_months,
        fixed,
        e.market_cents,
        cost,
        lambda k: min(1.0, (k + 1) / ramp),
        out,
        (
            _each(f"unit of {good}", e.market_cents, cost, fixed),
            f"It reaches full output {ramp} months after it opens and sells all of it.",
            "Prices, inputs and energy stay at this month's.",
        ),
        balance,
        smaller=(
            Smaller("smallest", "Start with the smallest plant", f"{smallest:,} {kind.unit}."),
        )
        if capacity > smallest
        else (),
    )


def cell_plant(
    state: GameState,
    company: int,
    chemistry: str,
    region: str,
    capacity: int,
    balance: Balance,
    data: GameData,
) -> Project:
    """A battery cell plant selling its cells at the market's price (49.2)."""
    cb = balance.vehicles.cell_plant
    kind = balance.facility.kinds[cb.kind]
    chem = vehicles_file(data).battery.chemistries.get(chemistry)
    if chem is None:
        raise ScalePreviewError(f"unknown chemistry {chemistry!r}")
    q = lifecycle.quote(state, company, cb.kind, region, capacity, balance, data)
    price = cells.market_cents(state, balance, data)
    inputs = sum(
        v * rg.price_cents(state, g, balance, data) for g, v in sorted(chem.inputs.items())
    )
    power = (
        cb.mwh_per_kwh
        * balance.refining.power_cents_per_mwh
        * power_index(state, region, balance, data)
    )
    cost = inputs / cb.yield_mature + power + price * cb.other_share
    fixed = q.capex_cents * cb.fixed_share / MONTHS + staff_cents(cb.kind, capacity, balance, data)
    learnt = _learning(cb.yield_start, cb.yield_mature, cb.learn)
    out = capacity * cells.KWH_PER_MWH * cb.yield_mature
    smallest = min(kind.sizes or (capacity,))
    smaller = [
        Smaller(
            "buy_cells",
            "Buy cells",
            f"No capital: cells sell at {short_money(price)} a kWh today.",
        )
    ]
    if capacity > smallest:
        smaller.append(
            Smaller("smallest", "Start with the smallest plant", f"{smallest:,} {kind.unit}.")
        )
    return works(
        "cell_plant",
        f"{kind.label}, {capacity:,} {kind.unit}",
        "kWh of cells a month",
        out,
        q.capex_cents,
        q.build_months,
        fixed,
        price,
        cost,
        learnt,
        out,
        (
            _each("kWh", price, cost, fixed),
            "It sells every cell it makes, to your own cars or on the market.",
            "Prices, metals and energy stay at this month's; cells have got cheaper every year.",
            OVERRUN,
        ),
        balance,
        smaller=tuple(smaller),
    )


def power(
    state: GameState,
    company: int,
    key: str,
    mw: float,
    region: str,
    balance: Balance,
    data: GameData,
) -> Project:
    """A power plant selling to the grid (46.2), or at the price its owner's sites would pay."""
    q = power_plants.quote(state, key, mw, region, False, balance, data)
    t = power_plants.type_def(data, key)
    price = grid.price_cents(state, region, balance, data) * (1 - balance.power.export_discount)
    cost = power_plants.marginal_usd_mwh(state, key, region, balance, data) * CENTS
    fixed = power_plants.fixed_usd_month(t, mw, grid.year_of(state.turn)) * CENTS
    kind = power_plants.PLANT_KIND
    fixed += staff_cents(kind, mw, balance, data)
    out = q.mwh_year / MONTHS
    return works(
        "power_plant",
        f"{t.label} plant, {mw:,.0f} MW",
        "MWh a month",
        out,
        q.capex_cents,
        q.build_months,
        fixed,
        price,
        cost,
        lambda _: 1.0,
        out,
        (
            _each("MWh", price, cost, fixed),
            f"It runs {q.capacity_factor:.0%} of the year and sells to the grid; what your own "
            f"sites use saves them {short_money(grid.price_cents(state, region, balance, data))}.",
            "Fuel, carbon and power prices stay at this month's.",
            OVERRUN,
        ),
        balance,
        smaller=(
            Smaller(
                "ppa",
                "Sign a power purchase agreement",
                "No capital: another owner's plant sells you its power at a fixed price.",
            ),
        ),
    )


def _good_share(balance: Balance) -> float:
    """The share of units an assembly line makes good, at the reference skill (26.2)."""
    y = balance.hardware.plant_yield
    return hf.plant_yield(y.base, y.skill_share, balance.fab.yield_.skill_ref)


def assembly(
    state: GameState,
    company: int,
    category: str,
    region: str,
    capacity: int,
    balance: Balance,
    data: GameData,
) -> Project:
    """An assembly plant: it saves a contract manufacturer's fee on each unit (26.2)."""
    if category not in balance.hardware.bom:
        raise ScalePreviewError(f"no contract manufacturer makes {category!r}")
    hb = balance.hardware
    kind = balance.facility.kinds[hb.plant_kind]
    q = lifecycle.quote(state, company, hb.plant_kind, region, capacity, balance, data)
    maker = min(hb.contract.manufacturers, key=lambda m: hb.contract.manufacturers[m].fee_mult)
    fee = manufacturing_fee_cents(balance, category, maker, hb.contract.cheap_city)
    good = _good_share(balance)
    slots = hb.bom[category].plant_slots
    cost = kind.variable_cents * slots / good
    limit = capacity * good / slots
    fixed = kind.fixed_opex_cents + staff_cents(hb.plant_kind, capacity, balance, data)
    sold = sum(
        m.units
        for p in state.company_products(company)
        if p.category == category
        and (m := state.production_of(p.id)) is not None
        and m.turn >= state.turn - 1
    )
    expected = min(limit, sold)
    label = data.category(category).label
    makes = (
        f"You sold {sold:,.0f} last month; the plant makes those."
        if sold > 0
        else "You sold none last month, so it would stand idle until you do."
    )
    return works(
        "assembly",
        f"{kind.label}, {capacity:,} {kind.unit}",
        "units a month",
        limit,
        q.capex_cents,
        q.build_months,
        fixed,
        fee,
        cost,
        lambda _: expected / limit if limit > 0 else 0.0,
        expected,
        (
            f"A contract manufacturer charges {short_money(fee)} for each unit of {label}; your "
            f"own line costs {short_money(cost)}, and {short_money(fixed)} a month to keep open.",
            makes,
        ),
        balance,
        smaller=(
            Smaller(
                "contract_manufacturing",
                "Use a contract manufacturer",
                f"No capital: {hb.contract.manufacturers[maker].label} makes them for "
                f"{short_money(fee)} each.",
            ),
        ),
    )


def vehicle_plant(
    state: GameState,
    company: int,
    region: str,
    capacity: int,
    balance: Balance,
    data: GameData,
) -> Project:
    """A car plant: what the company's own best line leaves a car, or a typical car (49.1)."""
    from tst.sim.vehicles import spec as vehicle_spec

    key = balance.vehicles.plant.kind
    kind = balance.facility.kinds[key]
    q = lifecycle.quote(state, company, key, region, capacity, balance, data)
    category = data.category(balance.vehicles.category)
    mine = [
        p
        for p in state.company_products(company)
        if p.category == category.key and p.status != "retired"
    ]
    car = max(mine, key=lambda p: (p.quality, -p.id), default=None)
    good = hf.plant_yield(
        balance.hardware.plant_yield.base,
        balance.hardware.plant_yield.skill_share,
        balance.fab.yield_.skill_ref,
    )
    if car is not None:
        priced = [x.price_cents for x in state.segments_of(car.id) if x.price_cents]
        priced += [x.price_cents for x in state.regional_segments_of(car.id) if x.price_cents]
        price = sum(priced) / len(priced) if priced else 0.0
        parts = vehicle_spec.unit_cost(state, car, balance, data).total
        source = f"{car.name}'s price and parts, as they are today"
    else:
        markets = category.markets
        price = sum(m.reference_price_cents for m in markets) / len(markets)
        parts = sum(m.hosting_cents for m in markets) / len(markets)
        source = "an average car's price and parts: you have no car line yet"
    cost = parts + kind.variable_cents / good
    fixed = kind.fixed_opex_cents + staff_cents(key, capacity, balance, data)
    limit = capacity * good
    smallest = min(kind.sizes or (capacity,))
    return works(
        "vehicle_plant",
        f"{kind.label}, {capacity:,} {kind.unit}",
        "cars a month",
        limit,
        q.capex_cents,
        q.build_months,
        fixed,
        price,
        cost,
        lambda _: 1.0,
        None,
        (
            f"Each car leaves {short_money(price - cost)}, on {source}.",
            f"The plant costs {short_money(fixed)} a month to run, staff included.",
            "The cash assumes it sells every car it can make; the scale is how many it must.",
        ),
        balance,
        smaller=(
            Smaller("smallest", "Start with the smallest plant", f"{smallest:,} {kind.unit}."),
        )
        if capacity > smallest
        else (),
    )


def data_centre(
    state: GameState,
    company: int,
    kind_key: str,
    region: str,
    capacity: int,
    balance: Balance,
    data: GameData,
) -> Project:
    """A data centre: it saves (or sells at) the spot price of its compute (22.2)."""
    from tst.sim.commodities import power as commodity_power

    kind = balance.facility.kinds[kind_key]
    if kind.output_good not in balance.compute.goods:
        raise ScalePreviewError(f"{kind.label} is not a data centre")
    q = lifecycle.quote(state, company, kind_key, region, capacity, balance, data)
    index = commodity_power.kind_index(state, kind_key, region, balance, data)
    opex = commodity_power.opex_cents(kind.opex_per_unit_cents, index)
    fixed = opex * capacity + staff_cents(kind_key, capacity, balance, data)
    price = compute.spot_unit_cents(state, kind.output_good, balance, data)
    needs = compute.allocate(state, company, balance, data)
    wanted = sum(
        n.units
        for n in compute.needs(state, company, balance, data)
        if n.good == kind.output_good and compute.serves(n.region, region, data)
    )
    served = sum(needs.used(f.id) for f in state.company_facilities(company) if f.kind == kind_key)
    left = max(0.0, wanted - served)
    expected = min(float(capacity), left)
    return works(
        "data_centre",
        f"{kind.label}, {capacity:,} {kind.unit}",
        f"{kind.unit} in use",
        float(capacity),
        q.capex_cents,
        q.build_months,
        fixed,
        price,
        0.0,
        lambda _: expected / capacity,
        expected,
        (
            f"A unit costs {short_money(price)} a month to rent today; running your own costs "
            f"{short_money(fixed)} a month in all, power and staff included.",
            f"Your products near there would fill {expected:,.0f} of its {capacity:,} units today; "
            "a cloud hosting line can sell the rest.",
        ),
        balance,
        smaller=(
            Smaller("cloud", "Keep renting", f"No capital: {short_money(price)} a unit a month."),
        ),
    )


def drug_plant(
    state: GameState, company: int, plant: str, balance: Balance, data: GameData
) -> Project:
    """A drug plant: it saves the difference between a contract maker's share of sales and the
    company's own cost of goods (55.6)."""
    spec = pd.file(data).plant(plant)
    capex = pd.cents(spec.capex, balance)
    fixed = float(pd.cents(spec.fixed_month, balance))
    kinds = [m for m in pd.file(data).modalities if KINDS[m.key] == plant]
    saved = sum(m.cmo_share - m.cogs_share for m in kinds) / len(kinds)
    contract = sum(m.cmo_share for m in kinds) / len(kinds)
    own = contract - saved
    mine = {
        p.id
        for p in state.pharma_programmes
        if p.company_id == company and KINDS[p.modality] == plant
    }
    months = [m for m in state.pharma_months if m.programme_id in mine]
    latest = max((m.turn for m in months), default=0)
    sales = sum(m.revenue_cents for m in months if m.turn == latest)
    dollars = sales / CENTS
    flows = []
    for i in range(balance.scaleview.preview.horizon_months):
        if i < spec.build_months:
            flows.append((float(capex) if i == 0 else 0.0, 0.0, 0.0))
        else:
            flows.append((0.0, fixed, sales * saved))
    return Project(
        kind="drug_plant",
        title=spec.label,
        unit="$ of drug sales a month",
        fixed_cents=fixed,
        margin_cents=saved * CENTS,
        limit=float("inf"),
        limit_label="your drugs' sales",
        expected=dollars,
        capex_cents=capex,
        flows=tuple(flows),
        assumptions=(
            f"A contract maker keeps {contract:.0%} of a drug's sales; your own plant costs "
            f"{own:.0%} of them, and {short_money(fixed)} a month to run.",
            f"Your drugs of this kind sold {short_money(sales)} last month.",
        ),
        smaller=(
            Smaller(
                "cmo",
                "Use a contract maker",
                f"No capital: it keeps {contract:.0%} of the sales.",
            ),
        ),
    )


def depot(
    state: GameState,
    company: int,
    city: str,
    capacity: int,
    balance: Balance,
    data: GameData,
) -> Project:
    """A robotaxi depot and the cars it serves, at a human driver's fare (53.4)."""
    rb = balance.robotics.robotaxi
    town = robotaxi.city(data, city)
    kind = balance.facility.kinds["depot"]
    q = lifecycle.quote(state, company, "depot", town.region, capacity, balance, data)
    smallest = min(kind.sizes or (capacity,))
    cars = capacity * rb.depot_cars
    car = float(interp(robotics_file(data).robotaxi.vehicle_cents, year_at(state.turn)))
    km = town.km_per_trip * (1 + rb.deadhead)
    cost = km * rb.kwh_per_km * rb.power_cents + rb.cleaning_cents
    per_car = rb.insurance_cents + rb.operator_cents / rb.cars_per_operator
    opex = kind.opex_per_unit_cents * capacity
    fixed = per_car * cars + opex + staff_cents("depot", capacity, balance, data)
    limit = cars * rb.max_rides_per_day * rb.days_per_month
    even = fixed / (town.fare_cents - cost) if town.fare_cents > cost else limit
    half = min(1.0, max(2 * even / limit, 0.5)) if limit > 0 else 0.0
    return works(
        "depot",
        f"A robotaxi depot in {town.label}, {capacity:,} cars",
        "rides a month",
        limit,
        q.capex_cents + round(car * cars),
        q.build_months,
        fixed,
        town.fare_cents,
        cost,
        lambda _: half,
        None,
        (
            f"A ride pays a human driver's fare, {short_money(town.fare_cents)}, and costs "
            f"{short_money(cost)} of power and cleaning.",
            f"Each car costs {short_money(car)} to buy and {short_money(per_car)} a month to "
            "insure and watch.",
            "A permit takes months more, and incidents cost money: neither is counted here.",
        ),
        balance,
        limit_label="what its cars can drive",
        smaller=(Smaller("smallest", "Start with the smallest depot", f"{smallest:,} cars."),)
        if capacity > smallest
        else (),
    )
