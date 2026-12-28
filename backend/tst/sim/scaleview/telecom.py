"""Scale previews of telecom orders (docs/formulas.md 72.2, M78): towers and radios, fibre, a
subsea cable, a spectrum bid, an MVNO and a network in one city.

Each is the real order (`telecom.actions`) placed on a copy of today's state with the money and
the energy to place it, put live, and played against the same months without it, so what a
company already has there counts once. Spectrum alone sells nothing: its preview adds the sites
that would cover the area it buys (72.1).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace

from tst.sim.data_models import Balance, GameData
from tst.sim.errors import TelecomRuleError
from tst.sim.facilities import lifecycle
from tst.sim.facilities.compute import home_region_of
from tst.sim.ledger import CASH, USD
from tst.sim.scaleview import market
from tst.sim.scaleview.models import Mvno
from tst.sim.scaleview.plants import staff_cents
from tst.sim.scaleview.preview import Project, Smaller, short_money
from tst.sim.state import GameState, with_segments
from tst.sim.telecom import actions as ta
from tst.sim.telecom import demand, mvno, services
from tst.sim.telecom import equipment as eq
from tst.sim.telecom import networks as nw
from tst.sim.telecom.config import CITY_AREA, Band
from tst.sim.telecom.data import MONTHS, THOUSAND, end_year_at, file
from tst.sim.telecom.models import SpectrumLicence

PLENTY = 10**18  # tunable-exempt: cents on the copy's books, so the order is never short
RESTED = 10**6  # tunable-exempt: energy on the copy, likewise
SALES_LEAD = 2.0  # tunable-exempt: 72.2: a sales team twice the size that only keeps its customers
PROBE = 1000.0  # tunable-exempt: customers a unit's margin is measured on


@dataclass(frozen=True, slots=True)
class Plan:
    """An order on the copy: the state with it live, what it costs and how long it takes."""

    state: GameState
    capex: tuple[tuple[int, float], ...]  # (months it is paid over, cents), one after another
    opex_cents: float  # a month more than without it
    notes: tuple[str, ...]


def _rich(company: int) -> dict[tuple[int, str, str], int]:
    return {(company, CASH, USD): PLENTY}


def _ready(state: GameState) -> GameState:
    """The copy's people with energy to spare."""
    return state.evolve(
        person_states=tuple(
            replace(p, energy=RESTED) if p.energy is not None else p for p in state.person_states
        )
    )


def _live(before: GameState, after: GameState) -> GameState:
    """What the order added, built and running now."""
    known = {f.id for f in before.facilities}
    return after.evolve(
        facilities=tuple(
            f
            if f.id in known
            else replace(
                f,
                status="live",
                on_time=f.capacity,
                ready_turn=after.turn,
                late_turn=after.turn,
            )
            for f in after.facilities
        )
    )


def _opex(state: GameState, company: int, balance: Balance, data: GameData) -> int:
    """The networks' running costs and the people they need, a month."""
    kinds = balance.telecom.kinds
    return sum(
        lifecycle.operating_cents(f, state.turn, balance)
        + staff_cents(f.kind, f.capacity, balance, data)
        for f in state.company_facilities(company)
        if f.kind in kinds
    )


def _built(
    before: GameState, after: GameState, company: int, balance: Balance, data: GameData
) -> Plan:
    known = {f.id for f in before.facilities}
    new = [f for f in after.facilities if f.id not in known]
    live = _live(before, after)
    return Plan(
        live,
        tuple((f.ready_turn - before.turn, float(f.capex_cents)) for f in new),
        _opex(live, company, balance, data) - _opex(before, company, balance, data),
        (),
    )


def growth(state: GameState, region: str, kind: str, balance: Balance, data: GameData) -> float:
    """The region's subscriptions' growth over the last year, as anyone can count them."""
    ago = state.evolve(turn=state.turn - MONTHS)
    then = demand.subscriptions(ago, region, kind, balance, data)
    now = demand.subscriptions(state, region, kind, balance, data)
    return now / then - 1.0 if then > 0 else 0.0


def _margin(
    line: market.Line, company: int, region: str, balance: Balance, data: GameData
) -> float:
    """What a customer leaves a month after hosting, wholesale and a partner's share, over the
    segments as the market splits (exact books on `PROBE` customers)."""
    s, pid = line.state, line.product.id
    size = market.market_size(s)
    if size <= 0:
        return 0.0
    home_rows = [
        replace(x, customers=PROBE * m.addressable / size)
        for x in s.segments_of(pid)
        if (m := s.market(line.product.category, x.segment)) is not None
    ]
    regional = [
        replace(x, customers=PROBE * rm.addressable / size)
        for x in s.regional_segments_of(pid)
        if (rm := s.regional_market(line.product.category, x.segment, x.region)) is not None
    ]
    _, revenue = services.books(with_segments(s, home_rows, regional), balance, data)
    # money-exact: estimate: a preview only shown, never posted
    return revenue.get((company, region), 0) / PROBE


def _flows(
    plan: Plan, before: Sequence[float], after: Sequence[float], running: float
) -> tuple[tuple[float, float, float], ...]:
    out: list[tuple[float, float, float]] = []
    for months, cents in plan.capex:
        if months <= 0:  # paid at once, with the first month of what follows
            out.append((cents, 0.0, 0.0))
        else:
            # money-exact: estimate: a preview only shown, never posted
            out += [(cents / months, 0.0, 0.0)] * months
    out += [(0.0, running, b - a) for a, b in zip(before, after, strict=True)]
    return tuple(out)


def _reach_of(line: market.Line, region: str, home: str, balance: Balance, data: GameData) -> float:
    fx = services.effects(None, line.state, balance, data)
    share = fx.reach(line.product.id, "" if region == home else region) if fx else 1.0
    return share * market.market_size(line.state)


def _project(
    state: GameState,
    plan: Plan,
    company: int,
    category: str,
    region: str,
    kind: str,
    title: str,
    unit: str,
    limit_label: str,
    notes: tuple[str, ...],
    smaller: tuple[Smaller, ...],
    balance: Balance,
    data: GameData,
) -> Project:
    home = home_region_of(state, balance, data)
    pb = balance.scaleview.preview
    tb = balance.telecom
    rate = growth(state, region, "fixed" if category == tb.fixed else "mobile", balance, data)
    line = market.with_line(plan.state, company, category, region, home, balance, data)

    def play(s: GameState) -> tuple[list[float], list[float]]:
        states = market.play(
            s,
            pb.horizon_months,
            balance,
            data,
            lambda x: services.effects(None, x, balance, data),
            lambda x, _: services.trim_to_capacity(x, balance, data),
            rate,
        )
        money = [
            float(services.books(x, balance, data)[1].get((company, region), 0)) for x in states
        ]
        return money, [market.customers(x, line.product.id) for x in states]

    after, won = play(line.state)
    old = market.with_line(state, company, category, region, home, balance, data)
    selling = not line.new and _reach_of(old, region, home, balance, data) > 0
    before = play(old.state)[0] if selling else [0.0] * len(after)
    running = plan.opex_cents
    assumed: tuple[str, ...]
    if line.new:
        running += pb.new_line_marketing_cents
        assumed = (
            f"You have no line to sell there yet: this assumes a new one as good as the average "
            f"on sale, with {short_money(pb.new_line_marketing_cents)} of marketing a month.",
        )
    else:
        assumed = (f"{line.product.name} as it is today, at its price there.",)
    margin = _margin(line, company, region, balance, data)
    if market.sales_led(category, data):
        # a team that wins twice what its customers' churn takes; it, not demand, sets the pace
        churn = max(data.segment(m.segment).base_churn for m in data.category(category).markets)
        people, pay = market.sellers(
            category,
            # money-exact: estimate: customers to replace, not money
            SALES_LEAD * churn * max(won, default=0.0),
            balance,
            data,
        )
        wins = people * market.seller_rate(category, balance, data)
        reached: list[float] = []
        for full in won:
            last = reached[-1] if reached else 0.0
            reached.append(min(full, last * (1.0 - churn) + wins))
        after = [
            b + (a - b) * (r / full if full > 0 else 0.0)
            for a, b, r, full in zip(after, before, reached, won, strict=True)
        ]
        won = reached
        running += pay
        assumed = (
            *assumed,
            f"It takes about {people} salespeople to sell it, {short_money(pay)} a month.",
        )
    return Project(
        kind=kind,
        title=title,
        unit=unit,
        fixed_cents=running,
        margin_cents=margin,
        limit=_reach_of(line, region, home, balance, data),
        limit_label=limit_label,
        expected=max(won, default=0.0),
        capex_cents=round(sum(c for _, c in plan.capex)),
        flows=_flows(plan, before, after, running),
        assumptions=(
            *notes,
            *plan.notes,
            *assumed,
            f"Each {unit[:-1]} leaves {short_money(round(margin))} a month after its own costs; "
            f"running costs are {short_money(round(running))} a month.",
            f"Rivals, prices and taste stay as today; the market grows {rate:+.1%} a year.",
        ),
        smaller=smaller,
    )


def _smaller(
    state: GameState, company: int, region: str, balance: Balance, data: GameData
) -> tuple[Smaller, ...]:
    """The ways into mobile that need less than a national network."""
    home = home_region_of(state, balance, data)
    out = []
    label = data.region(region).label
    there = mvno.hosts(state, region, home, balance, data)
    mb = balance.scaleview.mvno
    if there and state.scale.mvno(company, region) is None:
        out.append(
            Smaller(
                "mvno",
                f"Sell on {state.company(there[0][0]).name}'s network",
                f"An MVNO in {label} needs no spectrum or towers: {short_money(mb.setup_cents)} "
                f"to start, then {short_money(mb.monthly_cents)} a month and a wholesale price "
                "for each customer.",
            )
        )
    towns = [
        (ta.city_lease_cents(state, c.key, "low", balance, data), c.key)
        for c in file(data).cities
        if data.city(c.key).region == region
        and ta.lease_problem(state, company, c.key, "low", balance, data) is None
    ]
    if towns:
        cents, key = min(towns)
        sizes = balance.facility.kinds[balance.telecom.tower_kind].sizes or ()
        out.append(
            Smaller(
                "city",
                f"Build in one city, such as {data.city(key).label}",
                f"Its low-band spectrum leases for {short_money(cents)}, and "
                f"{min(sizes, default=0):,} sites cover it.",
            )
        )
    return tuple(out)


def _mobile(
    state: GameState,
    plan: Plan,
    company: int,
    region: str,
    kind: str,
    title: str,
    notes: tuple[str, ...],
    balance: Balance,
    data: GameData,
    smaller: tuple[Smaller, ...] | None = None,
) -> Project:
    if smaller is None:
        smaller = _smaller(state, company, region, balance, data)
    return _project(
        state,
        plan,
        company,
        balance.telecom.mobile,
        region,
        kind,
        title,
        "customers",
        "everyone your network would reach",
        notes,
        smaller,
        balance,
        data,
    )


def towers(
    state: GameState,
    action: ta.BuildTowers | ta.AddRadios,
    company: int,
    balance: Balance,
    data: GameData,
) -> Project:
    ready = _ready(state)
    after = ta.apply_telecom(ready, action, _rich(company), balance, data).state
    plan = _built(ready, after, company, balance, data)
    net = nw.network(plan.state, company, action.region, balance, data)
    label = data.region(action.region).label
    had = nw.network(state, company, action.region, balance, data).coverage
    notes = (
        (
            f"With these {action.sites:,} sites your network covers {net.coverage:.1%} of the "
            f"people in {label} (now {had:.1%}).",
        )
        if net.coverage > 0
        else (f"You hold no spectrum in {label}: sites there reach nobody until you do.",)
    )
    return _mobile(
        state,
        plan,
        company,
        action.region,
        "towers",
        f"{action.sites:,} sites in {label}",
        notes,
        balance,
        data,
    )


def orders_of(need: int, sizes: Sequence[int]) -> list[int]:
    """The orders that reach `need` with the fewest units to spare: at each step the largest
    that fits, or the one size that finishes it when that buys less."""
    out: list[int] = []
    left = need
    best: list[int] | None = None
    while left > 0:
        over = [s for s in sizes if s >= left]
        if over and (best is None or sum(out) + min(over) < sum(best)):
            best = [*out, min(over)]
        fits = [s for s in sizes if s <= left]
        if not fits:
            break
        out.append(max(fits))
        left -= out[-1]
    return out if left <= 0 or best is None else best


def _cover(
    state: GameState,
    company: int,
    region: str,
    band: Band,
    share: float,
    balance: Balance,
    data: GameData,
) -> tuple[Plan, int]:
    """The sites a licence still needs to cover its area on its band, with the newest radios
    that run on it, from the best supplier that may sell there."""
    f = file(data)
    have = nw.network(state, company, region, balance, data).sites
    need = max(0, math.ceil(nw.sites_needed(band, region, balance, data, share)) - have)
    if need == 0:
        return Plan(state, (), 0.0, ()), 0
    gens = [
        g.key
        for g in f.generations
        if ta.generation_open(state, g.key, data) and (band != "low" or not g.mid_band_needed)
    ]
    vendors = [
        v.key for v in f.vendors if eq.refusing_ban(state, region, v.key, balance, data) is None
    ]
    vendor = max(vendors, key=lambda k: (f.vendor(k).share_at(end_year_at(state.turn)), k))  # type: ignore[union-attr]
    sizes = sorted(balance.facility.kinds[balance.telecom.tower_kind].sizes or (need,))
    after = state
    for size in orders_of(need, sizes):
        order = ta.BuildTowers(_actor(state, company), region, size, gens[-1], vendor)
        after = ta.apply_telecom(_ready(after), order, _rich(company), balance, data).state
    built = _built(state, after, company, balance, data)
    months = max((m for m, _ in built.capex), default=0)
    return replace(built, capex=((months, sum(c for _, c in built.capex)),)), need


def _actor(state: GameState, company: int) -> int:
    who = state.founder_of(company)
    if who is None:
        who_id = next(e.person_id for e in state.employments if e.company_id == company)
        return who_id
    return who.id


def _licensed(
    state: GameState, company: int, region: str, area: str, band: Band, mhz: float, years: int
) -> GameState:
    t = state.telecom
    lic = SpectrumLicence(
        id=t.next_licence_id(),
        company_id=company,
        region=region,
        area=area,
        band=band,
        mhz=mhz,
        auction_id=0,
        paid_cents=0,
        turn=state.turn,
        expires_turn=state.turn + years * MONTHS,
    )
    return state.evolve(telecom=replace(t, licences=(*t.licences, lic)))


def spectrum_bid(
    state: GameState,
    company: int,
    auction_id: int,
    blocks: int,
    limit_cents: int,
    balance: Balance,
    data: GameData,
) -> Project:
    """A bid at its limit, with the network that would use what it wins."""
    a = next((x for x in state.telecom.auctions if x.id == auction_id), None)
    if a is None or not 0 < blocks <= a.blocks:
        raise TelecomRuleError("no such auction, or not that many blocks")
    area = file(data).region(a.region).area(a.area)
    share = area.share if area else 0.0
    label = area.label if area else a.area
    price = blocks * max(limit_cents, a.reserve_cents)
    held = _licensed(
        state, company, a.region, a.area, a.band, a.mhz * blocks / a.blocks, a.term_years
    )
    plan, sites = _cover(held, company, a.region, a.band, share, balance, data)
    wait = max(0, a.turn - state.turn)  # nothing is paid until the auction runs
    plan = replace(plan, capex=((wait, 0.0), (0, float(price)), *plan.capex))
    notes = (
        f"Spectrum sells nothing alone. This counts {short_money(price)} for the licence, if you "
        f"pay your limit, and the {sites:,} sites that cover {label} on this band.",
    )
    return _mobile(
        state,
        plan,
        company,
        a.region,
        "spectrum_bid",
        f"{label}: licence and network",
        notes,
        balance,
        data,
    )


def city(
    state: GameState, company: int, key: str, band: Band, balance: Balance, data: GameData
) -> Project:
    """A city's lease with the sites that cover it."""
    problem = ta.lease_problem(state, company, key, band, balance, data)
    if problem is not None:
        raise TelecomRuleError(problem)
    town = file(data).city(key)
    assert town is not None
    where = data.city(key)
    cb = balance.scaleview.city
    price = ta.city_lease_cents(state, key, band, balance, data)
    held = _licensed(state, company, where.region, CITY_AREA + key, band, cb.mhz, cb.term_years)
    plan, sites = _cover(held, company, where.region, band, town.share, balance, data)
    plan = replace(plan, capex=((0, float(price)), *plan.capex))
    notes = (
        f"This counts {short_money(price)} for the spectrum and the sites that cover "
        f"{where.label} on this band ({sites:,} needed; towers come in set sizes).",
    )
    smaller = tuple(
        x for x in _smaller(state, company, where.region, balance, data) if x.key == "mvno"
    )
    return _mobile(
        state,
        plan,
        company,
        where.region,
        "city",
        f"A network in {where.label}",
        notes,
        balance,
        data,
        smaller,
    )


def start_mvno(
    state: GameState, company: int, region: str, host_id: int, balance: Balance, data: GameData
) -> Project:
    home = home_region_of(state, balance, data)
    if host_id not in {c for c, _ in mvno.hosts(state, region, home, balance, data)}:
        raise TelecomRuleError("choose an operator that sells mobile in that region")
    mb = balance.scaleview.mvno
    signed = state
    if state.scale.mvno(company, region) is None:
        mvnos = (*state.scale.mvnos, Mvno(company, region, host_id, state.turn))
        signed = state.evolve(scale=replace(state.scale, mvnos=mvnos))
    plan = Plan(signed, ((0, float(mb.setup_cents)),), float(mb.monthly_cents), ())
    rate = file(data).wholesale_share_at(region, end_year_at(state.turn))
    host = state.company(host_id).name
    label = data.region(region).label
    notes = (
        f"{host} carries your customers for {rate:.0%} of the region's usual price; its network "
        f"reaches {mb.coverage:.0%} of the people in {label}.",
    )
    return _mobile(
        state, plan, company, region, "mvno", f"An MVNO in {label}", notes, balance, data, ()
    )


def fibre(
    state: GameState, action: ta.BuildFibre, company: int, balance: Balance, data: GameData
) -> Project:
    ready = _ready(state)
    after = ta.apply_telecom(ready, action, _rich(company), balance, data).state
    plan = _built(ready, after, company, balance, data)
    label = data.region(action.region).label
    homes = action.homes * THOUSAND
    sizes = balance.facility.kinds[balance.telecom.fibre_kind].sizes or ()
    least = min(sizes, default=action.homes)
    smaller = (
        (
            Smaller(
                "fibre",
                f"Start with {least * THOUSAND:,} homes",
                "One district of a city: the smallest build there is.",
            ),
        )
        if action.homes > least
        else ()
    )
    take = balance.telecom.fibre.max_take_up
    return _project(
        state,
        plan,
        company,
        balance.telecom.fixed,
        action.region,
        "fibre",
        f"Fibre past {homes:,} homes in {label}",
        "customers",
        "everyone it would pass",
        (f"At most {take:.0%} of the homes passed subscribe.",),
        smaller,
        balance,
        data,
    )


def cable(
    state: GameState, action: ta.BuildCable, company: int, balance: Balance, data: GameData
) -> Project:
    """A cable sells wholesale contracts at each landing; its preview sells in the first."""
    ready = _ready(state)
    after = ta.apply_telecom(ready, action, _rich(company), balance, data).state
    plan = _built(ready, after, company, balance, data)
    region = action.regions[0]
    ends = " and ".join(data.region(r).label for r in action.regions)
    return _project(
        state,
        plan,
        company,
        balance.telecom.wholesale,
        region,
        "cable",
        f"{action.name or 'A cable'}: {ends}",
        "contracts",
        "the carriers there",
        (
            f"Counts the contracts it sells in {data.region(region).label}; each landing sells "
            "its own.",
        ),
        (),
        balance,
        data,
    )
