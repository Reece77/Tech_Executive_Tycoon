"""M78's balance runs (docs/formulas.md 72.6): scale previews against what an order needed.

**Target 1.** Each capital-heavy order is previewed, then placed by a sensible script in the real
engine: the order's own action, its real build (with its hidden overrun), staff hired at the
market's pay and replaced when they leave. The same months are played without it, and the
difference between the two sets of books is the order's:

- **cash needed**: the deepest the difference goes, before interest and tax (72.2 leaves them out),
  against the preview's own running total over the same months;
- **break-even scale**: over the last year played, `fixed / margin a unit`, from the running costs
  the order's staff and sites really took and what each unit sold really left.

Printed by tools/m78_targets.py.
"""

from __future__ import annotations

import pickle
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from functools import cache
from math import ceil
from statistics import median
from typing import Final

from tst.balance import m40, m53
from tst.balance.game import PLAYER, Game, start_game
from tst.balance.m53 import NA, loaded
from tst.sim.actions.events import ChooseEvent
from tst.sim.actions.facilities import BuildFacility, StaffFacility
from tst.sim.automation.limits import salary_month
from tst.sim.calendar import ym_to_turn
from tst.sim.fabs.actions import BuildFab
from tst.sim.facilities import lifecycle
from tst.sim.finserv import banks
from tst.sim.finserv.actions import ApplyCharter, BankCapital, PartnerBank
from tst.sim.ledger import CASH, USD
from tst.sim.power.actions import BuildPlant
from tst.sim.refining.actions import BuildRefinery
from tst.sim.scaleview import market
from tst.sim.scaleview import units as scale_units
from tst.sim.scaleview.bank import FEE_MONTHS, risk_weight
from tst.sim.scaleview.orders import Order, project
from tst.sim.scaleview.preview import Project, deepest, preview
from tst.sim.scaleview.telecom import orders_of
from tst.sim.space.actions import PlanConstellation, SetLaunchSpec
from tst.sim.state import GameState, with_company, with_segments
from tst.sim.telecom import actions as ta
from tst.sim.telecom import mvno
from tst.sim.telecom import networks as nw
from tst.sim.telecom.data import file as telecom_file
from tst.sim.telecom.models import Auction
from tst.sim.vehicles.actions import BuildCellPlant

SEEDS: Final = tuple(range(1, 11))
MONTHS: Final = 12
LATEST: Final = 166  # months: played while an order waits for the grid, to the campaign's end
BAND: Final = 0.25  # target 1: within 25%
START: Final = ym_to_turn(2026, 1)  # where the seeds' worlds begin to differ
FUNDS: Final = 300_000_000_000  # cents: the idle company's cash until an order
STAKE: Final = 1_000_000_000_000  # cents: enough to place any order here and see it through
APART: Final = ("7000_interest", "8000_income_tax")  # not the preview's business (72.2)
STAFF: Final = ("6000_salaries", "6010_benefits")
OUTLAY: Final = ("1500_ppe",)


@cache
def _world_bytes(seed: int, until: int) -> bytes:
    """An idle, funded company to `until`, its cash set back to `FUNDS` each month: an event's
    money is a part of the company's size, so cash left alone compounds for years."""
    g = start_game(loaded(), seed, "funded_spinout")
    while g.state.turn < until:
        g.balances[(PLAYER, CASH, USD)] = FUNDS
        g.turn()
    g.state = with_company(g.state, replace(g.state.player, stage=4))
    return pickle.dumps((g.state, g.balances))


def world(seed: int, until: int) -> Game:
    state, balances = pickle.loads(_world_bytes(seed, until))
    return Game(loaded(), state, balances)


@dataclass(slots=True)
class Books:
    """An arm's months: each month's balances and state."""

    game: Game
    balances: list[dict[tuple[int, str, str], int]] = field(default_factory=list)
    states: list[GameState] = field(default_factory=list)
    placed: int = 0  # cash paid with the order itself
    events: list[int] = field(default_factory=lambda: [0])  # cash from inbox events so far

    def of(self, account: str, i: int) -> int:
        return self.balances[i].get((PLAYER, account, USD), 0)

    def cash(self, i: int) -> int:
        """Cash before interest, tax and inbox events: an event is drawn for the whole company
        at its size, and its first choice's money would drown an order's."""
        return self.of(CASH, i) + sum(self.of(a, i) for a in APART) - self.events[i]

    def play(self) -> None:
        g = self.game
        before = g.balances.get((PLAYER, CASH, USD), 0)
        for event in g.state.open_events(PLAYER):  # as Game.turn answers them, but counted
            if event.severity == "critical" and event.status == "open":
                g.act(ChooseEvent(g.founder_id, event.id, event.choices[0].key))
        answered = g.balances.get((PLAYER, CASH, USD), 0) - before
        g.turn()
        assert g.last_result is not None
        drawn = answered + sum(
            line.amount
            for e in g.last_result.ledger_entries
            if e.entity_id == PLAYER and e.memo.startswith("Event: ")
            for line in e.lines
            if line.account == CASH
        )
        self.balances.append(dict(g.balances))
        self.states.append(g.state)
        self.events.append(self.events[-1] + drawn)


@dataclass(frozen=True, slots=True)
class Case:
    """An order a sensible script places. `setup` prepares the company (shared by the arm that
    does not order), `place` acts on the order, `tend` runs each month after it."""

    kind: str
    months: int
    setup: Callable[[Game], None]
    order: Callable[[Game], Order]
    place: Callable[[Game], None]
    units: Callable[[GameState], float]
    fixed: Callable[[GameState], float]  # the month's running costs, staff apart
    tend: Callable[[Game], None] | None = None
    # running costs a month that are not paid monthly: a fee or replacements spread over their life
    spread: Callable[[GameState], float] = lambda s: 0.0
    # what waits for a drawn date (the grid) is played on until it has run a year, up to LATEST
    waits: bool = False
    # what the business has kept of its own profit (a bank's), which its owner's cash never shows
    kept: Callable[[GameState], float] = lambda s: 0.0


@dataclass(frozen=True, slots=True)
class Reading:
    kind: str
    seed: int
    verdict: str
    scale_said: float | None
    scale_needed: float | None
    cash_said: int
    cash_needed: int
    limit: float = float("inf")  # the most it can sell: a scale past it is no scale at all
    note: str = ""

    @property
    def scale_ratio(self) -> float | None:
        """Said over needed. 1 when both say it can never pay at the size ordered, or both say
        it pays from the first customer; None when only one of them says never."""
        said, needed = (
            None if x is None or x > self.limit else x for x in (self.scale_said, self.scale_needed)
        )
        if said is None and needed is None:
            return 1.0
        if said is None or needed is None:
            return None
        if needed == 0:
            return 1.0 if said == 0 else None
        return said / needed

    @property
    def cash_ratio(self) -> float:
        return self.cash_said / max(1, self.cash_needed)


def rest(g: Game) -> None:
    """The founder's energy back: the script acts beyond a month's energy."""
    g.state = g.state.evolve(person_states=m53._rested(g.state))


def act(g: Game, action: object) -> None:
    rest(g)
    if not g.act(action):  # type: ignore[arg-type]
        raise RuntimeError(f"refused: {action} {dict(g.refused)}")
    rest(g)


def staff_sites(g: Game) -> None:
    """Every site of the player's the people it needs, at the market's pay (22.2)."""
    from tst.balance import fixtures

    b, d = g.loaded.balance, g.loaded.game_data
    for f in list(g.state.facilities):
        if f.company_id != PLAYER or f.status == "closed" or f.live_capacity(g.state.turn) <= 0:
            continue
        s = lifecycle.staffing(g.state, f, b)
        if s.staff >= s.needed:
            continue
        roles = lifecycle.kind_of(f, b).staff_roles
        name = f"site {f.id}"
        for i in range(s.staff, s.needed):
            role = roles[i % len(roles)]
            g.state, _ = fixtures.hire(
                g.state, g.loaded, role, "mid", 1, name, 12 * salary_month(role, b, d),
                (f.id * 1000 + g.state.turn) * 40 + i,
            )  # fmt: skip
        unit = next(u.id for u in g.state.units if u.name == name)
        now = g.state.facility(f.id)
        if now is not None and now.unit_id != unit:
            act(g, StaffFacility(g.founder_id, f.id, unit))


def opened(base: bytes) -> Books:
    state, balances = pickle.loads(base)
    g = Game(loaded(), state, balances)
    return Books(g, [dict(g.balances)], [g.state])


def played(books: Books, months: int, case: Case | None = None) -> Books:
    """The arm played on to `months`, tended by `case` where it ordered."""
    while len(books.states) <= months:
        if case is not None and case.tend is not None:
            case.tend(books.game)
        staff_sites(books.game)
        books.play()
    return books


def arm(case: Case, base: bytes, ordered: bool, months: int) -> Books:
    books = opened(base)
    if not ordered:
        return played(books, months)
    g = books.game
    case.place(g)
    books.placed = books.of(CASH, 0) - g.balances.get((PLAYER, CASH, USD), 0)
    played(books, months, case)
    while case.waits and len(books.states) <= LATEST and not _ran_a_year(case, books):
        played(books, len(books.states), case)
    return books


def _ran_a_year(case: Case, books: Books) -> bool:
    return all(case.units(s) > 0 for s in books.states[-MONTHS:])


def prepared(case: Case, seed: int) -> bytes:
    g = world(seed, START)
    case.setup(g)
    g.turn()  # a line made by hand holds its features from its first month
    g.balances[(PLAYER, CASH, USD)] = STAKE
    return pickle.dumps((g.state, g.balances))


def said(case: Case, base: bytes) -> tuple[Project, str]:
    state, balances = pickle.loads(base)
    g = Game(loaded(), state, balances)
    b, d = g.loaded.balance, g.loaded.game_data
    p = project(g.state, PLAYER, case.order(g), b, d)
    return p, preview(p, g.state, PLAYER, g.cash, b, d).verdict


def measure(case: Case, seed: int, base: bytes, without: Books) -> Reading:
    p, verdict = said(case, base)
    with_it = arm(case, base, True, case.months)
    n = len(with_it.states) - 1
    played(without, n)
    gap = [with_it.cash(i) - without.cash(i) for i in range(n + 1)]
    start = gap[0]
    needed = max(0, with_it.placed, -min(x - start for x in gap[1:]))
    # the last year's months
    tail = range(n - MONTHS + 1, n + 1)
    outlay = sum(
        books.of(a, n) - books.of(a, n - MONTHS) for a in OUTLAY for books in (with_it,)
    ) - sum(without.of(a, n) - without.of(a, n - MONTHS) for a in OUTLAY)
    earned: float = gap[n] - gap[n - MONTHS] + outlay
    earned += sum(
        sign * (case.kept(x.states[n]) - case.kept(x.states[n - MONTHS]))
        for sign, x in ((1, with_it), (-1, without))
    )
    staff = sum(
        (with_it.of(a, n) - with_it.of(a, n - MONTHS))
        - (without.of(a, n) - without.of(a, n - MONTHS))
        for a in STAFF
    )
    fixed = staff + sum(case.fixed(with_it.states[i]) - case.fixed(without.states[i]) for i in tail)
    sold = sum(case.units(with_it.states[i]) - case.units(without.states[i]) for i in tail)
    margin = (earned + fixed) / sold if sold > 0 else 0.0
    fixed += sum(case.spread(with_it.states[i]) - case.spread(without.states[i]) for i in tail)
    scale = fixed / MONTHS / margin if margin > 0 else None
    return Reading(
        kind=case.kind,
        seed=seed,
        verdict=verdict,
        scale_said=p.fixed_cents / p.margin_cents if p.margin_cents > 0 else None,
        scale_needed=scale,
        cash_said=round(deepest(p.flows[:n])),
        cash_needed=needed,
        limit=p.limit,
        note=f"month {n}; units {sold / MONTHS:,.0f} of {p.limit:,.0f}; margin {margin:,.0f} said "
        f"{p.margin_cents:,.0f}; fixed {fixed / MONTHS / 100:,.0f} said {p.fixed_cents / 100:,.0f}",
    )


# --- plants -----------------------------------------------------------------------------------


def _nothing(g: Game) -> None:
    return None


def _month[M](rows: Sequence[object], get: Callable[[object], M | None]) -> list[M]:
    return [m for r in rows if (m := get(r)) is not None]


FAB = Case(
    "fab",
    84,
    _nothing,
    lambda g: Order("fab", NA, what="n28", size=25_000),
    lambda g: act(g, BuildFab(g.founder_id, "n28", NA, 25_000)),
    lambda s: sum(f.month.sold + f.month.own for f in s.fabs if f.month is not None),
    lambda s: sum(f.month.fixed_cents for f in s.fabs if f.month is not None),
    waits=True,
)


def _refinery_fixed(s: GameState) -> float:
    b = loaded().balance
    return sum(
        f.live_capacity(s.turn - 1) * b.refining.recipes[r.recipe].fixed_cents / MONTHS
        for r in s.refineries
        if (f := s.facility(r.facility_id)) is not None and f.company_id == PLAYER
    )


REFINERY = Case(
    "refinery",
    60,
    _nothing,
    lambda g: Order("refinery", NA, what="li_converter", size=25_000),
    lambda g: act(g, BuildRefinery(g.founder_id, "li_converter", NA, 25_000)),
    lambda s: sum(r.month.output for r in s.refineries if r.month is not None),
    _refinery_fixed,
)


def _power_fixed(s: GameState) -> float:
    from tst.sim.power import grid, plants

    d = loaded().game_data
    out = 0.0
    for p in s.plants:
        f = s.facility(p.facility_id)
        if f is None or f.company_id != PLAYER or f.live_capacity(s.turn - 1) <= 0:
            continue
        t = plants.type_def(d, p.type)
        out += plants.fixed_usd_month(t, p.mw, grid.year_of(s.turn)) * 100
    return out


POWER = Case(
    "power_plant",
    84,
    _nothing,
    lambda g: Order("power_plant", NA, what="solar_storage", size=100),
    lambda g: act(g, BuildPlant(g.founder_id, "solar_storage", 100.0, NA)),
    lambda s: sum(p.month.output_mwh for p in s.plants if p.month is not None),
    _power_fixed,
    waits=True,
)
CELLS = Case(
    "cell_plant",
    60,
    _nothing,
    lambda g: Order("cell_plant", NA, what="nmc", size=500),
    lambda g: act(g, BuildCellPlant(g.founder_id, NA, 500, "nmc")),
    lambda s: sum(p.month.made_kwh for p in s.cell_plants if p.month is not None),
    lambda s: sum(p.month.fixed_cents for p in s.cell_plants if p.month is not None),
)

# --- telecom ----------------------------------------------------------------------------------


def _customers(category: str) -> Callable[[GameState], float]:
    def count(s: GameState) -> float:
        ids = [p.id for p in s.company_products(PLAYER) if p.category == category]
        return sum(market.customers(s, i) for i in ids)

    return count


def _network_fixed(s: GameState) -> float:
    b = loaded().balance
    return sum(
        lifecycle.operating_cents(f, s.turn - 1, b)
        for f in s.company_facilities(PLAYER)
        if f.kind in b.telecom.kinds
    ) + sum(b.scaleview.mvno.monthly_cents for _ in s.scale.mvnos)


def _mobile(g: Game) -> None:
    g.state, _ = m53._mobile_line(g.state)


def _host(g: Game) -> int:
    return mvno.hosts(g.state, NA, NA, g.loaded.balance, g.loaded.game_data)[0][0]


MVNO = Case(
    "mvno",
    48,
    _mobile,
    lambda g: Order("mvno", NA, host_id=_host(g)),
    lambda g: act(g, ta.StartMvno(g.founder_id, NA, _host(g))),
    _customers("mobile"),
    _network_fixed,
)


def _city(g: Game) -> None:
    act(g, ta.LeaseCitySpectrum(g.founder_id, "new_york", "low"))
    act(g, ta.BuildTowers(g.founder_id, NA, 250, "g4", "ericsson"))


CITY = Case(
    "city",
    60,
    _mobile,
    lambda g: Order("city", city="new_york", band="low"),
    _city,
    _customers("mobile"),
    _network_fixed,
)


def _licensed(g: Game) -> None:
    _mobile(g)
    for band, mhz in (("low", 20.0), ("mid", 100.0)):
        g.state = m53._licence(g.state, band, mhz, 0)


TOWERS = Case(
    "towers",
    60,
    _licensed,
    lambda g: Order("towers", NA, size=5000, generation="g5", vendor="ericsson"),
    lambda g: act(g, ta.BuildTowers(g.founder_id, NA, 5000, "g5", "ericsson")),
    _customers("mobile"),
    _network_fixed,
)


def _fixed_line(g: Game) -> None:
    """A fixed line like the mobile one, on sale everywhere."""
    g.state, pid = m53._mobile_line(g.state)
    d = g.loaded.game_data
    cat = d.category(g.loaded.balance.telecom.fixed)
    p = g.state.product(pid)
    assert p is not None
    from tst.sim.products.models import ProductSegment
    from tst.sim.state import with_product

    rows = [
        ProductSegment(pid, m.segment, m.reference_price_cents, 0.0, False, g.state.turn)
        for m in cat.markets
    ]
    state = g.state.evolve(
        product_segments=tuple(x for x in g.state.product_segments if x.product_id != pid),
        regional_segments=tuple(x for x in g.state.regional_segments if x.product_id != pid),
        product_regions=tuple(x for x in g.state.product_regions if x.product_id != pid),
    )
    state = with_product(state, replace(p, category=cat.key, name="Nova Fibre"))
    g.state = with_segments(state, rows, [])


FIBRE = Case(
    "fibre",
    60,
    _fixed_line,
    lambda g: Order("fibre", NA, size=100),
    lambda g: act(g, ta.BuildFibre(g.founder_id, NA, 100)),
    _customers("fixed_broadband"),
    _network_fixed,
)

# --- spectrum, banks, space and drugs -------------------------------------------------------


def _auctioned(g: Game) -> None:
    """A mobile line, and an American low-band auction announced for next quarter on the terms of
    the last one held (62.2)."""
    _mobile(g)
    t = g.state.telecom
    last = max(
        (a for a in t.auctions if a.area == m53.US and a.band == "low"),
        key=lambda a: (a.turn, a.id),
    )
    sale = replace(
        last,
        id=max(a.id for a in t.auctions) + 1,
        key="m78",
        turn=g.state.turn + 3,
        history=False,
        status="announced",
        bid_company_id=None,
        bid_blocks=0,
        bid_limit_cents=0,
        rounds=0,
        price_cents=0,
        awards=(),
    )
    g.state = g.state.evolve(telecom=replace(t, auctions=(*t.auctions, sale)))


def _sale(s: GameState) -> Auction:
    return next(a for a in s.telecom.auctions if a.key == "m78")


def _bid(s: GameState) -> tuple[int, int, int]:
    """(auction, blocks, limit): two blocks at up to three times the reserve, which wins on
    every seed; at twice it, established operators outbid it."""
    a = _sale(s)
    return a.id, 2, 3 * a.reserve_cents


def _network_after_win(g: Game) -> None:
    """The towers that cover the area, ordered the month the licence is won."""
    a = _sale(g.state)
    if all(x.company_id != PLAYER for x in a.awards) or any(
        f.kind == "tower" for f in g.state.company_facilities(PLAYER)
    ):
        return
    b, d = g.loaded.balance, g.loaded.game_data
    area = telecom_file(d).region(a.region).area(a.area)
    need = ceil(nw.sites_needed(a.band, a.region, b, d, area.share if area else 1.0))
    for size in orders_of(need, sorted(b.facility.kinds[b.telecom.tower_kind].sizes or (need,))):
        act(g, ta.BuildTowers(g.founder_id, NA, size, "g4", "ericsson"))


SPECTRUM = Case(
    "spectrum",
    60,
    _auctioned,
    lambda g: Order(
        "spectrum",
        auction_id=_bid(g.state)[0],
        blocks=_bid(g.state)[1],
        limit_cents=_bid(g.state)[2],
    ),
    lambda g: act(g, ta.BidSpectrum(g.founder_id, *_bid(g.state))),
    _customers("mobile"),
    _network_fixed,
    _network_after_win,
)

FEES: Final = 3.0  # x the reference fee: at 1.0 an account's hosting costs more than it pays


def _banking(g: Game) -> None:
    """A banking line at home, priced to leave something on each account."""
    g.state, pid = m40._line(g.state, g.loaded.balance.finserv.banking_category, "Nova Bank")
    rows = [
        replace(x, price_cents=round((x.price_cents or 0) * FEES)) for x in g.state.segments_of(pid)
    ]
    g.state = with_segments(g.state, rows, [])
    g.state = g.state.evolve(
        regional_segments=tuple(x for x in g.state.regional_segments if x.product_id != pid),
        product_regions=tuple(x for x in g.state.product_regions if x.product_id != pid),
    )


def _bank_fee(s: GameState) -> float:
    """A charter's fee over ten years, as the preview spreads it (72.5)."""
    fee = loaded().balance.finserv.bank.charter_fee_cents / FEE_MONTHS
    return sum(fee for x in s.finserv.banks if x.company_id == PLAYER and x.status != "partner")


def _capital(g: Game, most: int | None = None) -> None:
    """The capital the bank's lending will need, put in as it grows (at most `most` cents)."""
    b, d = g.loaded.balance, g.loaded.game_data
    x = g.state.finserv.bank_in(PLAYER, NA)
    if x is None or x.status != "chartered":
        return
    asked = banks.requirement(x, g.state.turn, d, b) * risk_weight(b, d)
    short = round(x.deposits_cents * asked) - x.equity_cents
    if most is not None:
        short = min(short, most)
    if short > 0:
        act(g, BankCapital(g.founder_id, x.id, short))


def _retained(s: GameState) -> float:
    return sum(
        x.equity_cents - x.capital_in_cents
        for x in s.finserv.banks
        if x.company_id == PLAYER and x.status == "chartered"
    )


PARTNER = Case(
    "partner_bank",
    48,
    _banking,
    lambda g: Order("partner_bank", NA),
    lambda g: act(g, PartnerBank(g.founder_id, NA)),
    _customers("banking"),
    lambda s: 0.0,
)
CHARTER = Case(
    "charter",
    60,
    _banking,
    lambda g: Order("charter", NA),
    lambda g: act(g, ApplyCharter(g.founder_id, NA)),
    _customers("banking"),
    lambda s: 0.0,
    _capital,
    _bank_fee,
    kept=_retained,
)

PAYLOAD: Final = 20_000.0
SALESPEOPLE: Final = 2


def _launch_line(g: Game) -> None:
    g.state, _ = m40._line(g.state, g.loaded.balance.space.launch, "Nova Launch")


def _launch_id(s: GameState) -> int:
    return next(p.id for p in s.company_products(PLAYER) if p.category == "launch")


def _launcher(g: Game) -> None:
    pid = _launch_id(g.state)
    act(g, SetLaunchSpec(g.founder_id, pid, PAYLOAD, "recovery"))
    act(g, BuildFacility(g.founder_id, g.loaded.balance.space.site_kind, NA, 1))


def _sellers(g: Game) -> None:
    """Two salespeople on the launch line, replaced when they leave (launches are sold, 11.3)."""
    from tst.balance import fixtures

    b, d = g.loaded.balance, g.loaded.game_data
    name, role = "Launch sales", market.SELLER
    unit = next((u for u in g.state.units if u.name == name and u.status == "active"), None)
    have = sum(e.unit_id == unit.id for e in g.state.staff(PLAYER)) if unit is not None else 0
    if have >= SALESPEOPLE:
        return
    g.state, _ = fixtures.hire(
        g.state, g.loaded, role, "mid", SALESPEOPLE - have, name,
        12 * salary_month(role, b, d), g.state.turn * 40 + 7,
    )  # fmt: skip
    pid = _launch_id(g.state)
    g.state = g.state.evolve(
        units=tuple(replace(u, product_id=pid) if u.name == name else u for u in g.state.units)
    )


def _flown(s: GameState) -> float:
    return 12.0 * sum(
        1
        for x in s.space.launches
        if x.company_id == PLAYER and x.turn == s.turn - 1 and x.purpose == "customer"
    )


def _sites_fixed(s: GameState) -> float:
    b = loaded().balance
    kind = b.facility.kinds[b.space.site_kind]
    live = sum(
        f.kind == b.space.site_kind and f.live_capacity(s.turn - 1) > 0
        for f in s.company_facilities(PLAYER)
    )
    return float(live * kind.fixed_opex_cents)


LAUNCH = Case(
    "launch_vehicle",
    72,
    _launch_line,
    lambda g: Order(
        "launch_vehicle",
        NA,
        size=1,
        product_id=_launch_id(g.state),
        payload_kg=PAYLOAD,
        reuse="recovery",
    ),
    _launcher,
    _flown,
    _sites_fixed,
    _sellers,
)


def _imagery(g: Game) -> None:
    g.state, _ = m40._line(g.state, g.loaded.balance.space.eo, "Nova Imagery")


def _imagery_id(s: GameState) -> int:
    return next(p.id for p in s.company_products(PLAYER) if p.category == "earth_observation")


def _eo_plan(g: Game) -> PlanConstellation:
    return PlanConstellation(
        g.founder_id, "Nova", "eo", _imagery_id(g.state), 1, 150.0, 60, 10, 1, None, False, True
    )


def _eo_order(g: Game) -> Order:
    p = _eo_plan(g)
    return Order(
        "constellation",
        product_id=p.product_id,
        constellation_kind=p.constellation_kind,
        shells=p.shells,
        mass_kg=p.mass_kg,
        life_months=p.life_months,
        build_per_month=p.build_per_month,
        launches_per_month=p.launches_per_month,
        insured=True,
    )


def _grounds(s: GameState) -> float:
    """Ground stations, while anything is in orbit (56.2)."""
    b = loaded().balance
    up = any(c.cohorts for c in s.space.constellations if c.company_id == PLAYER)
    return float(b.space.constellation.ground_station_cents) if up else 0.0


def _replacements(s: GameState) -> float:
    """The satellites in orbit, spread over their lives."""
    return sum(
        x.cost_cents / max(1, x.retire_turn - x.launch_turn)
        for c in s.space.constellations
        if c.company_id == PLAYER
        for x in c.cohorts
    )


CONSTELLATION = Case(
    "constellation",
    54,
    _imagery,
    _eo_order,
    lambda g: act(g, _eo_plan(g)),
    _customers("earth_observation"),
    _grounds,
    spread=_replacements,
)

DRUG: Final = "type2_diabetes"
STRONG: Final = 3.0  # efficacy of a molecule that works, so every stage is paid for


def programme(seed: int, base: bytes) -> Reading:
    """A drug whose trials all succeed, which is what the preview's cash is for (72.2): the
    engine's own pipeline, stage by stage, against the plan's costs. Its sales are the same in
    both, so the scale moves with the costs alone."""
    from tst.balance import m42
    from tst.sim.pharma import pipeline
    from tst.sim.rng import RngFactory

    state, balances = pickle.loads(base)
    g = Game(loaded(), state, balances)
    b, d = g.loaded.balance, g.loaded.game_data
    order = Order("programme", what=DRUG)
    p = project(g.state, PLAYER, order, b, d)
    rng = RngFactory(seed)
    run = m42._cohort(g.state, rng, g.loaded, "discovery", 1, False)
    one = replace(run.pharma_programmes[0], indication=DRUG, area="metabolic", efficacy=STRONG)
    one = replace(one, modality="small_molecule")
    months = pipeline.stage_months(one, "discovery", "standard", b, d)
    cost = pipeline.stage_cost_cents(one, "discovery", 0, months, b, d)
    run = run.evolve(pharma_programmes=(replace(one, cost_cents=cost),))
    _, spent = m42._play(run, rng, g.loaded, 300)
    sold = b.pharma.demand.horizon_years * MONTHS
    support = p.fixed_cents - p.capex_cents / sold
    return Reading(
        kind="programme",
        seed=seed,
        verdict=preview(p, g.state, PLAYER, g.cash, b, d).verdict,
        scale_said=p.fixed_cents / p.margin_cents,
        scale_needed=(spent / sold + support) / p.margin_cents,
        cash_said=p.capex_cents,
        cash_needed=spent,
        note="every trial succeeds",
    )


CASES: Final = {
    c.kind: c
    for c in (
        *(FAB, REFINERY, POWER, CELLS),
        *(MVNO, CITY, TOWERS, FIBRE, SPECTRUM),
        *(PARTNER, CHARTER, LAUNCH, CONSTELLATION),
    )
}


def middle(ratios: Sequence[float | None]) -> float:
    """The median ratio; a disagreement on whether it can ever pay sorts as the largest miss."""
    return median(9.99 if r is None else r for r in ratios)


def within(ratio: float) -> bool:
    return abs(ratio - 1.0) <= BAND


def alike(case: Case, kinds: Sequence[str]) -> list[str]:
    """The cases of `kinds` that start as `case` does, so they share the arm that never orders."""
    return [k for k in kinds if k in CASES and CASES[k].setup is case.setup]


def run_seed(seed: int, kinds: Sequence[str] = (*CASES, "programme")) -> list[Reading]:
    out = []
    twins: dict[object, tuple[bytes, int, Books]] = {}
    for kind in kinds:
        if kind == "programme":
            out.append(programme(seed, prepared(FAB, seed)))
            continue
        case = CASES[kind]
        have = twins.get(case.setup)
        if have is None or have[1] < case.months:
            base = prepared(case, seed) if have is None else have[0]
            longest = max(CASES[k].months for k in alike(case, kinds))
            have = (base, longest, arm(case, base, False, longest))
            twins[case.setup] = have
        out.append(measure(case, seed, have[0], have[2]))
    return out


# --- targets 2 and 3 --------------------------------------------------------------------------

MVNO_START: Final = ym_to_turn(2015, 1)
MVNO_CASH: Final = 3_000_000_000  # cents: $30M
MVNO_BY: Final = ym_to_turn(2020, 1)
MVNO_MIN: Final = 6
PARENT_CASH: Final = 40_000_000_000  # cents: $400M, playtest 8's kind of group
PARENT_KEEPS: Final = 10_000_000_000  # cents: capital goes into the bank only above this
PARENT_MONTHS: Final = 72
WARNINGS: Final = (6, 3, 1)


@dataclass(frozen=True, slots=True)
class Small:
    """An MVNO started in January 2015 with $30M, played to January 2020."""

    seed: int
    alive: bool
    lowest: int  # cents: the least cash it held
    last_year: int  # cents: what 2019 added to its cash
    customers: float

    @property
    def met(self) -> bool:
        return self.alive and self.last_year > 0


def small_way_in(seed: int) -> Small:
    """A company with nothing but an average mobile line on another operator's network, and the
    marketing the preview gives such a line (72.2)."""
    g = world(seed, MVNO_START)
    b = g.loaded.balance
    pb = b.scaleview.preview
    rivals = [p for p in g.state.products if p.category == b.telecom.mobile and p.status == "live"]
    quality = sum(p.quality for p in rivals) / max(1, len(rivals))
    g.state, pid = m53._mobile_line(g.state)
    g.state = g.state.evolve(
        products=tuple(
            replace(
                p,
                quality=quality,
                held_feature=quality,
                brand=pb.new_line_brand,
                marketing_budget_cents=pb.new_line_marketing_cents,
            )
            if p.id == pid
            else p
            for p in g.state.products
        )
    )
    g.balances[(PLAYER, CASH, USD)] = MVNO_CASH
    act(g, ta.StartMvno(g.founder_id, NA, _host(g)))
    held = [g.cash]
    while g.state.turn < MVNO_BY and not g.state.ended:
        g.turn()
        held.append(g.cash)
    alive = not g.state.ended
    return Small(
        seed=seed,
        alive=alive,
        lowest=min(held),
        last_year=held[-1] - held[-1 - MONTHS] if alive else 0,
        customers=market.customers(g.state, pid),
    )


@dataclass(frozen=True, slots=True)
class Parent:
    """A parent that pours its cash into a profitable bank and cannot pay its own bills."""

    seed: int
    options: bool  # takes the dividend, the stake sale and the bank's sale when warned
    failed: int | None  # the month it went under
    beside_profit: bool  # a unit was profitable in its last months
    warned: tuple[tuple[int, int], ...]  # (threshold, month first given), of the last shortage

    @property
    def met(self) -> bool:
        """No failure beside a profitable unit without all three warnings before it."""
        if self.failed is None or not self.beside_profit:
            return True
        given = {m for m, t in self.warned if t < self.failed}
        return given == set(WARNINGS)


def _use_options(g: Game) -> None:
    """What a warned parent does: the dividend the rules allow, then a stake, then a sale."""
    b, d = g.loaded.balance, g.loaded.game_data
    levels = {w.months for w in g.state.scale.warned(PLAYER)}
    for u in scale_units.units(g.state, PLAYER, g.balances, b, d):
        if u.kind != "bank":
            continue
        can = scale_units.payable(g.state, u, g.balances, b, d).amount_cents
        rest(g)
        if can > 0:
            g.act(scale_units.UnitDividend(g.founder_id, u.kind, u.id, can))
        rest(g)
        bank = next(x for x in g.state.finserv.banks if x.id == u.id)
        most = scale_units.most_stake_bp(bank, b)
        if 3 in levels and most > 0:
            g.act(scale_units.SellBankStake(g.founder_id, u.id, most))
        rest(g)
        if 1 in levels:
            g.act(scale_units.SellUnit(g.founder_id, u.kind, u.id))


def parent_run(seed: int, options: bool) -> Parent:
    g = world(seed, START)
    _banking(g)
    g.turn()
    g.balances[(PLAYER, CASH, USD)] = PARENT_CASH
    act(g, ApplyCharter(g.founder_id, NA))
    b, d = g.loaded.balance, g.loaded.game_data
    given: dict[int, int] = {}
    profit = False
    for _ in range(PARENT_MONTHS):
        if g.cash > PARENT_KEEPS:
            _capital(g, g.cash - PARENT_KEEPS)
        warned = g.state.scale.warned(PLAYER)
        if options and warned:
            _use_options(g)
        found = scale_units.units(g.state, PLAYER, g.balances, b, d)
        profit = any(u.profitable for u in found)
        g.turn()
        now = {w.months: w.turn for w in g.state.scale.warned(PLAYER)}
        if g.state.ended:
            given |= now
            return Parent(seed, options, g.state.turn, profit, tuple(sorted(given.items())))
        given = now
    return Parent(seed, options, None, profit, tuple(sorted(given.items())))


@dataclass(frozen=True, slots=True)
class SeedRow:
    seed: int
    orders: tuple[Reading, ...]
    small: Small
    alone: Parent
    helped: Parent


def seed_row(seed: int) -> SeedRow:
    return SeedRow(
        seed,
        tuple(run_seed(seed)),
        small_way_in(seed),
        parent_run(seed, options=False),
        parent_run(seed, options=True),
    )


def run(seeds: Sequence[int] = SEEDS, workers: int = 1) -> list[SeedRow]:
    if workers <= 1:
        return [seed_row(s) for s in seeds]
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(seed_row, seeds))


def _m(cents: float) -> str:
    return f"${cents / 1e8:,.1f}M"


def _r(ratio: float | None) -> str:
    return "never/pays" if ratio is None else f"{ratio:.2f}"


def report(rows: Sequence[SeedRow]) -> str:
    """The targets' table, then every seed's reading of target 1."""
    n = len(rows)
    out = []
    seeds: list[str] = []
    for i, first in enumerate(rows[0].orders):
        each = [r.orders[i] for r in rows]
        scale = middle([x.scale_ratio for x in each])
        cash = middle([x.cash_ratio for x in each])
        out.append(
            (
                f"1 {first.kind}: preview over what it needed",
                "0.75-1.25 (median)",
                f"scale {scale:.2f}, cash {cash:.2f}",
                within(scale) and within(cash),
            )
        )
        seeds.append(
            f"| {first.kind} | {' '.join(_r(x.scale_ratio) for x in each)} "
            f"| {' '.join(_r(x.cash_ratio) for x in each)} |"
        )
    small = [r.small for r in rows]
    good = sum(x.met for x in small)
    need = ceil(MVNO_MIN * n / len(SEEDS))
    out.append(
        (
            "2 an MVNO from $30M in 2015 is cash-positive by 2020",
            f">= {need} of {n}",
            f"{good} (2019 added {_m(min(x.last_year for x in small))} to "
            f"{_m(max(x.last_year for x in small))}; "
            f"least cash {_m(min(x.lowest for x in small))})",
            good >= need,
        )
    )
    alone = [r.alone for r in rows]
    failed = [x for x in alone if x.failed is not None]
    silent = sum(not x.met for r in rows for x in (r.alone, r.helped))
    saved = sum(r.helped.failed is None for r in rows if r.alone.failed is not None)
    out.append(
        (
            "3 parents failing beside a profitable unit without three warnings",
            "none",
            f"{silent} ({len(failed)} of {n} failed taking no option; "
            f"{saved} of those survived taking them)",
            silent == 0 and bool(failed),
        )
    )
    lines = [
        f"M78 targets (docs/formulas.md 72.6), seeds {', '.join(str(r.seed) for r in rows)}",
        "",
        "| Target | Band | Reading | Met |",
        "| --- | --- | --- | --- |",
        *(f"| {a} | {b} | {c} | {'yes' if ok else 'no'} |" for a, b, c, ok in out),
        "",
        "Target 1, each seed (said / needed):",
        "",
        "| Order | Scale | Cash |",
        "| --- | --- | --- |",
        *seeds,
    ]
    return "\n".join(lines)
