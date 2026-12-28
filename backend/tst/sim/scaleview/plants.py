"""Scale previews of plants (docs/formulas.md 72.2, M78): fabs, refining plants, battery cells,
power, assembly and vehicle plants, data centres, drug plants and robotaxi depots.

A plant's capacity is the most it can sell, so its scale is the use at which it breaks even:
running costs a month / what a unit leaves. Commodities are at their expected prices once it
runs (`eased`), other prices and energy at this month's; a fab's or cell plant's yield is learnt
at the reference skill; the hidden overrun of a build is not known and is said so. Depreciation
is not counted: the capital is, when it is paid.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Final

from simcore.kernel import dmath

from tst.sim.actions.hardware import manufacturing_fee_cents
from tst.sim.automation.limits import salary_month
from tst.sim.commodities import commodity
from tst.sim.data_models import Balance, GameData
from tst.sim.errors import ScalePreviewError
from tst.sim.fabs import actions as fab_actions
from tst.sim.fabs import market as fm
from tst.sim.fabs import plants as fab_plants
from tst.sim.fabs.models import Fab
from tst.sim.facilities import compute, goods, lifecycle
from tst.sim.facilities import formulas as ff
from tst.sim.facilities.config import month_to_turn
from tst.sim.hardware import formulas as hf
from tst.sim.pharma import data as pd
from tst.sim.pharma.demand import KINDS
from tst.sim.power import demand, grid, queues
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
EASED: Final = (
    "Metals and chemicals drift back toward their ten-year median prices, and the usual "
    "shortages are counted in."
)
BASIS_POINTS: Final = 10_000  # tunable-exempt: basis points in 1
CHIPS: Final = "foundry_wafer"  # tunable-exempt: components_history.yaml: the wafer index
SETTLED: Final = 24  # tunable-exempt: 72.2: the months a plant has run when its scale is read
HALF: Final = 0.5  # tunable-exempt: 72.2: the least use a smaller order is sized for
CADENCE: Final = 60  # tunable-exempt: 72.2: the months whose prices set a yearly trend


def staff_cents(kind_key: str, capacity: float, balance: Balance, data: GameData) -> int:
    """A month's pay of the people a facility of this size needs, at the market's mid band."""
    kind = balance.facility.kinds[kind_key]
    need = ff.staff_needed(round(capacity), kind.staff_per)
    roles = kind.staff_roles
    pay = sum(salary_month(r, balance, data) for r in roles) / len(roles)
    return need * round(pay * (1 + balance.payroll.benefits_bp / BASIS_POINTS))


def _typical(lo: float, hi: float, skew: float = 1.0) -> float:
    """The usual overrun of builds like this: the average of the range they fall in. This one's
    own is drawn at the order and shown only once it is known (38.2, 46.4)."""
    return lo + (hi - lo) / (1.0 + skew)


def _overrun(share: float) -> str:
    return (
        f"Builds like this usually cost about {share:.0%} more than quoted, which is counted "
        "here; nobody knows yet what this one will."
    )


def _same(_: int) -> float:
    return 1.0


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
    trend: Callable[[int], float] | None = None,
    wait: int = 0,
) -> Project:
    """A plant's months: its capital in equal parts while it is built, then `use(months live)` of
    its capacity sold at `price_cents` a unit costing `cost_cents`. `trend`: the price's part of
    today's that many months from the order (its scale is read `SETTLED` months after it opens);
    `wait`: months from the order until the grid connects it, unstaffed until then."""
    flows = []
    opens = max(build_months, wait)
    then = opens + SETTLED
    price_at = trend if trend is not None else _same
    last = capex_cents
    for i in range(balance.scaleview.preview.horizon_months):
        if i < build_months:
            part = last // (build_months - i)
            last -= part
            flows.append((float(part), 0.0, 0.0))
            continue
        units = capacity * use(i - opens) if i >= opens else 0.0
        running = fixed_cents if i >= opens else 0.0
        # money-exact: estimate: a preview only shown, never posted
        flows.append((0.0, running + units * cost_cents, units * price_cents * price_at(i)))
    return Project(
        kind=kind,
        title=title,
        unit=unit,
        fixed_cents=fixed_cents,
        # money-exact: estimate: a preview only shown, never posted
        margin_cents=price_cents * price_at(then) - cost_cents,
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


def swings(good: str, balance: Balance, data: GameData) -> float:
    """What shocks usually add to a good's price (33.1): the mean of the log price over its
    trend's middle, as a factor. The mean of the price itself would be higher still, but rare
    spikes make it: most games never see it."""
    cb = balance.commodity
    top = data.commodities.good(good).top_share if data.commodities is not None else 0.0
    monthly = lasting = raised = 0.0
    for kind, chance in commodity.shock_chances(cb, top):
        s = cb.shocks[kind]
        months, rise = (s.months.lo + s.months.hi) / 2, (s.rise.lo + s.rise.hi) / 2
        full = float(dmath.log(1.0 + rise))
        fading = ((1.0 + rise) * full - rise) / rise  # the mean of ln(1 + p), p from rise to 0
        monthly += chance
        lasting += chance * months
        raised += chance * months * (full + fading)
    cycle = 1.0 + lasting + monthly * cb.gap_months  # x 1/monthly: months from start to start
    return float(dmath.exp(raised / cycle))


def _cell_level(
    state: GameState, metals: float, months: int, balance: Balance, data: GameData
) -> float | None:
    """Where the learning curve (49.2) puts a kWh in `months`, over its history's mean: at the
    middle of the learning range (a game's own rate is hidden) and this year's output of cells.
    `metals`: the metals' cost then over today's."""
    vb, world = balance.vehicles, state.vehicle_world
    if state.turn < vb.start_turn or world.base_cumulative_gwh <= 0:
        return None
    last = vb.start_turn - 1
    made = max(world.cumulative_gwh, world.base_cumulative_gwh)
    made += cells.year_gwh(state, balance, data) * months / MONTHS
    rate = (vb.learning.rate.lo + vb.learning.rate.hi) / 2
    learnt = dmath.pow(made / world.base_cumulative_gwh, dmath.log2(1 - rate))
    m = vb.learning.metals_share
    # money-exact: ratio: a share, not an amount
    now = cells.metals_cents(state, balance, data) / cells.metals_cents(state, balance, data, last)
    # money-exact: ratio: a share, not an amount
    level = cells.history_cell_cents(last, data) * ((1 - m) * learnt + m * now * metals)
    return float(max(vb.learning.floor_cents, level))


def eased(state: GameState, months: int, balance: Balance, data: GameData) -> GameState:
    """The month with commodity prices drifted `months` toward their public long run (33.1), as
    they do from 2026, with their usual shocks: metals toward their ten-year medians, battery
    cells down their learning curve. Before then, today's."""
    if data.commodity_history is None:
        return state
    keep = float(dmath.pow(balance.commodity.phi, months / MONTHS))
    known = {h.key: h for h in data.commodity_history.goods}

    def moved(good: str, index: float, level: float) -> float:
        to = level * float(dmath.pow(index / level, keep))
        return to * swings(good, balance, data)

    rows = []
    for g in state.supply:
        h = known.get(g.good)
        if h is not None and state.turn > h.last_turn and h.key != balance.vehicles.cell_good:
            level = h.long_run / h.mean_2010_2019
            g = replace(g, index=moved(g.good, g.index, level), allocation=1.0)
        rows.append(g)
    later = state.evolve(supply=tuple(rows))
    cell = known.get(balance.vehicles.cell_good)
    if cell is None or state.turn <= cell.last_turn:
        return later
    today = cells.metals_cents(state, balance, data)
    # money-exact: ratio: a share, not an amount
    metals = cells.metals_cents(later, balance, data) / today if today > 0 else 1.0
    to = _cell_level(state, metals, months, balance, data)
    if to is None:
        return later
    mean = cell.mean_2010_2019 * CENTS
    rows = [
        replace(g, index=moved(g.good, g.index, to / mean), allocation=1.0)
        if g.good == cell.key
        else g
        for g in rows
    ]
    return state.evolve(supply=tuple(rows))


def grid_wait(state: GameState, region: str, data: GameData) -> int:
    """The region's median wait for a grid connection today (46.3), months."""
    return round(queues.median_months(state, region, data)) if data.power is not None else 0


def load_wait(state: GameState, region: str, mwh: float, balance: Balance, data: GameData) -> int:
    """The wait of a fab or data centre drawing `mwh` a month; 0 when it need not queue."""
    if state.turn < month_to_turn(balance.power.start):
        return 0
    if demand.mw(mwh, balance) <= balance.power.queue.min_mw:
        return 0
    return grid_wait(state, region, data)


def _queued(wait: int, build_months: int) -> tuple[str, ...]:
    if wait <= build_months:
        return ()
    return (
        f"The grid takes about {wait} months to connect it, {wait - build_months} more than it "
        "takes to build; power of its own on the site would save the wait.",
    )


def _learning(start: float, mature: float, learn: float) -> Callable[[int], float]:
    """Yield over mature yield, `months` after a plant goes live, at the reference skill (38.2)."""

    def at(months: int) -> float:
        got = mature - (mature - start) * float(dmath.pow(1 - learn, months))
        return got / mature

    return at


def _chips_yearly(state: GameState, balance: Balance, data: GameData) -> float:
    """What chip supplies cost next year for each dollar today: 22.4's mean change; before 2026,
    the last five years'."""
    if data.components is None or state.turn > data.components.good(CHIPS).last_turn:
        return 1.0 + balance.supply.change.mean
    index = goods.index_now(state, CHIPS, data)
    ago = goods.index_now(state.evolve(turn=state.turn - CADENCE), CHIPS, data)
    return float(dmath.pow(index / ago, MONTHS / CADENCE))


def _wafer_trend(
    state: GameState, node: str, yearly: float, balance: Balance, data: GameData
) -> Callable[[int], float]:
    """A node's wafer price as a part of today's, `months` on: a step down for each newer node
    that arrives, at its public or planned month (38.1), and chips' `yearly` change."""
    tl = fm.timeline(state, balance, data)
    decay = 1.0 - balance.fab.price_decay
    keys = [k for k in fm.nodes_file(data).node_keys() if fm.offered(state, k, balance, data)]
    planned = [fm.planning_turn(state, k, balance, data) for k in keys]
    rank, edge = keys.index(node), keys.index(tl.leading(state.turn))
    behind = max(0, edge - rank)

    def at(months: int) -> float:
        newest = max((i for i, t in enumerate(planned) if t <= state.turn + months), default=edge)
        steps = max(0, max(edge, newest) - rank) - behind
        return float(dmath.pow(decay, steps) * dmath.pow(yearly, months / MONTHS))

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
    # money-exact: estimate: a preview only shown, never posted
    power = mwh * balance.refining.power_cents_per_mwh * power_index(state, region, balance, data)
    later = eased(state, max(1, q.ready_turn - state.turn) + SETTLED, balance, data)
    cost = fab_plants.materials_cents(later, probe, balance, data, public=True) + power
    kind = fab_plants.fab_kind(balance)
    over = _typical(fb.overrun.lo, fb.overrun.hi)
    # money-exact: estimate: a preview only shown, never posted
    capex = round(q.capex_cents * (1 + over))
    # money-exact: estimate: a preview only shown, never posted
    fixed = capex * fb.fixed_share / MONTHS + staff_cents(kind, capacity, balance, data)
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
    wait = load_wait(state, region, mwh * capacity, balance, data)
    yearly = _chips_yearly(state, balance, data)
    trend = _wafer_trend(state, node, yearly, balance, data)
    settled = max(months, wait) + SETTLED
    left = trend(settled)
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
        capex,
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
            f"By its third year its wafers sell for about {left:.0%} of today's price: chips get "
            "cheaper, and older processes most of all.",
            EASED,
            *_queued(wait, months),
            _overrun(over),
        ),
        balance,
        smaller=tuple(smaller),
        trend=trend,
        wait=wait,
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
    later = eased(state, q.build_months + SETTLED, balance, data)
    e = estimate(later, company, recipe, region, balance, data, capacity)
    out = capacity * r.per_capacity_unit * e.yield_ / r.yield_ / MONTHS
    cost = e.input_cents + e.power_cents + e.other_cents
    over = _typical(balance.refining.overrun.lo, balance.refining.overrun.hi)
    # money-exact: estimate: a preview only shown, never posted
    fixed = capacity * r.fixed_cents / MONTHS + staff_cents(r.kind, capacity, balance, data)
    good = r.output_good.replace("_", " ")
    ramp = max(1, r.ramp_months)
    smallest = min(kind.sizes or (capacity,))
    return works(
        "refinery",
        f"{kind.label}, {capacity:,} {kind.unit}",
        f"units of {good} a month",
        out,
        # money-exact: estimate: a preview only shown, never posted
        round(q.capex_cents * (1 + over)),
        q.build_months,
        fixed,
        e.market_cents,
        cost,
        lambda k: min(1.0, (k + 1) / ramp),
        out,
        (
            _each(f"unit of {good}", e.market_cents, cost, fixed),
            f"It reaches full output {ramp} months after it opens and sells all of it.",
            EASED,
            _overrun(over),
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
    later = eased(state, q.build_months + SETTLED, balance, data)
    today = cells.market_cents(state, balance, data)
    price = cells.market_cents(later, balance, data)
    inputs = sum(
        # money-exact: estimate: a preview only shown, never posted
        v * rg.price_cents(later, g, balance, data)
        for g, v in sorted(chem.inputs.items())
    )
    power = (
        # money-exact: estimate: a preview only shown, never posted
        cb.mwh_per_kwh
        * balance.refining.power_cents_per_mwh
        * power_index(state, region, balance, data)
    )
    # money-exact: estimate: a preview only shown, never posted
    cost = inputs / cb.yield_mature + power + price * cb.other_share
    over = _typical(cb.overrun.lo, cb.overrun.hi)
    # money-exact: estimate: a preview only shown, never posted
    capex = round(q.capex_cents * (1 + over))
    # money-exact: estimate: a preview only shown, never posted
    fixed = capex * cb.fixed_share / MONTHS + staff_cents(cb.kind, capacity, balance, data)
    learnt = _learning(cb.yield_start, cb.yield_mature, cb.learn)
    out = capacity * cells.KWH_PER_MWH * cb.yield_mature
    smallest = min(kind.sizes or (capacity,))
    smaller = [
        Smaller(
            "buy_cells",
            "Buy cells",
            f"No capital: cells sell at {short_money(today)} a kWh today.",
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
        capex,
        q.build_months,
        fixed,
        price,
        cost,
        learnt,
        out,
        (
            _each("kWh", price, cost, fixed),
            "It sells every cell it makes, to your own cars or on the market.",
            f"Cells sell for {short_money(today)} today. They get cheaper as the world makes "
            "more of them, and dearer with their metals. Energy stays at this month's price.",
            EASED,
            _overrun(over),
        ),
        balance,
        smaller=tuple(smaller),
    )


def power_plant(
    state: GameState,
    company: int,
    key: str,
    mw: float,
    region: str,
    balance: Balance,
    data: GameData,
    on_site: bool = False,
) -> Project:
    """A power plant selling to the grid (46.2), or at the price its owner's sites would pay.
    `on_site`: behind the meter, so it waits for no connection (46.4)."""
    q = power_plants.quote(state, key, mw, region, on_site, balance, data)
    t = power_plants.type_def(data, key)
    # money-exact: estimate: a preview only shown, never posted
    price = grid.price_cents(state, region, balance, data) * (1 - balance.power.export_discount)
    cost = power_plants.marginal_usd_mwh(state, key, region, balance, data) * CENTS
    fixed = power_plants.fixed_usd_month(t, mw, grid.year_of(state.turn)) * CENTS
    kind = power_plants.PLANT_KIND
    fixed += staff_cents(kind, mw, balance, data)
    span = balance.power.plants.overrun[key]
    over = _typical(span.lo, span.hi, balance.power.plants.overrun_skew)
    build = power_plants.true_months(key, q.build_months, over, balance)
    out = q.mwh_year / MONTHS
    wait = 0 if on_site else grid_wait(state, region, data)
    return works(
        "power_plant",
        f"{t.label} plant, {mw:,.0f} MW",
        "MWh a month",
        out,
        # money-exact: estimate: a preview only shown, never posted
        round(q.capex_cents * (1 + over)),
        build,
        fixed,
        price,
        cost,
        lambda _: 1.0,
        out,
        (
            _each("MWh", price, cost, fixed),
            f"It runs {q.capacity_factor:.0%} of the year and sells to the grid; what your own "
            f"sites use saves them {short_money(grid.price_cents(state, region, balance, data))}.",
            *_queued(wait, build),
            "Fuel, carbon and power prices stay at this month's.",
            _overrun(over),
        ),
        balance,
        wait=wait,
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
    # money-exact: estimate: a preview only shown, never posted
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
    # money-exact: estimate: a preview only shown, never posted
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
    draws = data.power.draws if data.power is not None else {}
    wait = load_wait(state, region, capacity * draws.get(kind_key, 0.0), balance, data)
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
            *_queued(wait, q.build_months),
        ),
        balance,
        wait=wait,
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
    # money-exact: estimate: a preview only shown, never posted
    dollars = sales / CENTS
    flows = []
    for i in range(balance.scaleview.preview.horizon_months):
        if i < spec.build_months:
            flows.append((float(capex) if i == 0 else 0.0, 0.0, 0.0))
        else:
            # money-exact: estimate: a preview only shown, never posted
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
    # money-exact: estimate: a preview only shown, never posted
    cost = km * rb.kwh_per_km * rb.power_cents + rb.cleaning_cents
    # money-exact: estimate: a preview only shown, never posted
    per_car = rb.insurance_cents + rb.operator_cents / rb.cars_per_operator
    opex = kind.opex_per_unit_cents * capacity
    fixed = per_car * cars + opex + staff_cents("depot", capacity, balance, data)
    limit = cars * rb.max_rides_per_day * rb.days_per_month
    # money-exact: ratio: a share, not an amount
    even = fixed / (town.fare_cents - cost) if town.fare_cents > cost else limit
    half = min(1.0, max(2 * even / limit, HALF)) if limit > 0 else 0.0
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
