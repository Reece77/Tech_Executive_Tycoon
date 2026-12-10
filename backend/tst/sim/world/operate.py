"""Chain companies' month (docs/formulas.md 41.1-41.2): simplified operations and books, and
each good's balance factor for the next month's price.

For each good, demand a year is the rest of the world's baseline (December 2025's output grown
at the data's `demand_growth`, times the regions' mean cycle multiplier) plus the player's
purchases; supply is every producer's output at normal running: `base_utilisation` of chain
producers' live capacity plus the player's output sold to the market (M28 decision: so the
price answers a tight or slack market, not only one at the edge of capacity). What chain
producers actually make is the demand left after the player, inside their utilisation band of
live capacity, and every live facility of the good runs at that utilisation. The market turns
plant by plant: a month mothballs at most the dearest facility of a good that qualifies and
restarts at most the cheapest (M28 decision). The factor for
next month is `balance_factor(demand, supply)`.

A facility's month: output x this month's price is revenue; output x its cash cost (region's
power, cost position) is cost of goods; fixed costs a month (less when mothballed); straight-line
depreciation. A facility whose cash cost tops spot `mothball_months` in a row, in a market
not short by the hurdle, mothballs; a mothballed one restarts after spot tops its cost x
(1 + hurdle), or the market is short by the hurdle, `restart_months` in a row, and closes after
`close_months` mothballed. A company's books post as one entry a month, interest on its debt at
the base rate plus the spread; a shortfall of cash is borrowed while net debt stays under
`max_leverage` x a year's EBITDA or `asset_lending` x its plant's net book, else counts toward
failure after `insolvent_months`. Cash above `repay_cash_months` of costs repays debt.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from fractions import Fraction
from typing import Any, Final

from simcore.kernel import dmath
from simcore.kernel.money import Cents, exact, times

from tst.sim.calendar import ym_to_turn
from tst.sim.data_models import Balance, GameData
from tst.sim.fabs import market
from tst.sim.fabs import nodes as nd
from tst.sim.finance import macro
from tst.sim.ledger import (
    ACCUMULATED_DEPRECIATION,
    CASH,
    COGS,
    COMMODITY_REVENUE,
    DEBT,
    DEPRECIATION,
    FOUNDRY_SALES,
    GENERAL_ADMIN,
    INTEREST,
    PPE,
    AccountCode,
    CurrencyCode,
    LedgerEntry,
    account_balance,
    ledger_line,
)
from tst.sim.state import GameState, with_company
from tst.sim.world import data as wd
from tst.sim.world import formulas as wf
from tst.sim.world import pipeline
from tst.sim.world import query as wq
from tst.sim.world.config import FOUNDRY_GOOD, WorldBalance
from tst.sim.world.models import ChainCompany, WorldFacility, WorldGood
from tst.sim.world.news import Item

MONTHS: Final = 12  # tunable-exempt: calendar
PERCENT: Final = 100.0  # tunable-exempt: the base rate is in % a year
SHORT: Final = 0.7  # tunable-exempt: 41.8 target 3's "supply under 70% of demand"
THOUSAND: Final = 1000  # tunable-exempt: fab slots are thousand starts a month
HALF: Final = 0.5  # tunable-exempt: a half-life halves


# --- Demand and the player's flows ---------------------------------------------------------------


def cycle_mean(state: GameState) -> float:
    """The regions' mean demand multiplier this month (41.6); 1 before any cycle."""
    xs = [c.multiplier for c in state.region_cycles]
    return sum(xs) / len(xs) if xs else 1.0


def baseline(state: GameState, good: str, turn: int, balance: Balance, data: GameData) -> float:
    """The rest of the world's demand a year in `turn`: December 2025's output grown at the
    data's rate; from dynasty.beyond.start_year that rate decays toward a mature one (M67,
    66.3), compounded continuously: years T past the start add
    T ln(1 + m) + (ln(1 + g) - ln(1 + m)) h / ln 2 (1 - 2^(-T / h)) to the log."""
    start = wd.world_capacity(data, good, nd.HISTORY_END) * balance.world.base_utilisation
    growth = wd.demand_growth(data, good)
    beyond = balance.dynasty.beyond
    first = ym_to_turn(beyond.start_year, 1)
    years = max(0, min(turn, first) - nd.HISTORY_END) / MONTHS
    level = start * dmath.pow(1 + growth, years)
    if turn <= first:
        return float(level)
    t = (turn - first) / MONTHS
    hl = beyond.goods.half_life_years
    lm = dmath.log1p(min(beyond.goods.mature_growth, growth))
    lg = dmath.log1p(growth)
    gap = (lg - lm) * hl / dmath.log(2.0) * (1 - dmath.pow(HALF, t / hl))
    return float(level * dmath.exp(t * lm + gap))


def player_flows(
    state: GameState, balance: Balance, data: GameData
) -> dict[str, tuple[float, float]]:
    """The player's group's (supply to the market, purchases) a year by good: refineries' and
    mines' output not used inside the group, own fabs' foundry slots; deals' volumes and
    refineries' bought inputs."""
    goods = set(wd.all_goods(data))
    supply: dict[str, float] = {}
    demand: dict[str, float] = {}
    last = state.turn - 1
    for r in state.refineries:
        m = r.month
        recipe = balance.refining.recipes.get(r.recipe)
        if m is None or recipe is None or m.turn < last:
            continue
        if recipe.output_good in goods:
            supply[recipe.output_good] = supply.get(recipe.output_good, 0.0) + max(
                0.0, m.output - m.to_group
            )
        if recipe.input_good in goods:
            bought = m.input_spot + m.input_contract
            demand[recipe.input_good] = demand.get(recipe.input_good, 0.0) + bought
    for mine in state.mines:
        if mine.history and mine.history[-1].turn >= last and mine.commodity in goods:
            supply[mine.commodity] = supply.get(mine.commodity, 0.0) + mine.history[-1].output_t
    slots = market.player_slots(state) * THOUSAND
    if slots:
        supply[FOUNDRY_GOOD] = supply.get(FOUNDRY_GOOD, 0.0) + slots
    if state.power_months:  # M32 (46.7): the group's exports, and its grid and PPA energy
        from tst.sim.group.assets import group_ids

        group = group_ids(state)
        for pm in state.power_months:
            good = wd.POWER_PREFIX + pm.region
            if pm.turn < last or pm.company_id not in group or good not in goods:
                continue
            supply[good] = supply.get(good, 0.0) + pm.exported_mwh
            demand[good] = demand.get(good, 0.0) + pm.grid_mwh + pm.ppa_mwh
    out = {g: (supply.get(g, 0.0) * MONTHS, demand.get(g, 0.0) * MONTHS) for g in goods}
    for deal in state.commodity_deals:
        if deal.good in goods and deal.running(state.turn):
            s, d = out[deal.good]
            out[deal.good] = (s, d + deal.volume_year)
    return out


# --- The month -------------------------------------------------------------------------------


def operate(
    state: GameState,
    balance: Balance,
    data: GameData,
    balances: Mapping[tuple[int, AccountCode, CurrencyCode], Cents],
) -> tuple[GameState, list[LedgerEntry], list[Item]]:
    wb = balance.world
    turn = state.turn
    news: list[Item] = []
    names = {c.company_id: state.company(c.company_id).name for c in state.chain_companies}
    alive = {c.id for c in state.chain()}

    # The opening pipeline arrives (41.2, M28r), then builds finish.
    facilities: list[WorldFacility] = []
    for f in pipeline.grow(state, list(state.world_facilities), balance, data):
        if f.status == "building" and f.ready_turn <= turn:
            if f.company_id in alive:
                f = replace(f, status="live")
                news.append(
                    Item(
                        "built",
                        f"{names[f.company_id]} brings new {wd.label(data, f.good)} capacity "
                        f"on line in {_country(data, f.country)}",
                        f.company_id,
                        region=f.region,
                        good=f.good,
                    )
                )
            else:
                f = replace(f, status="closed", closed_turn=turn)
        facilities.append(f)

    flows = player_flows(state, balance, data)
    mean = cycle_mean(state)
    prices = {g: wq.price_usd(state, g, balance, data) for g in wd.all_goods(data)}
    contracted = {
        g: sum(o.volume for o in state.world_offtakes if o.good == g and o.end_turn >= turn)
        for g in wd.all_goods(data)
    }
    utilisation: dict[str, float] = {}
    goods_out: list[WorldGood] = []
    for g in wd.all_goods(data):
        live = [f for f in facilities if f.good == g and f.status == "live"]
        capacity = sum(f.capacity for f in live)
        p_supply, p_demand = flows[g]
        demand = baseline(state, g, turn, balance, data) * mean + p_demand
        made = wf.producers_output(demand, p_supply, capacity, wb) if capacity > 0 else 0.0
        utilisation[g] = made / capacity if capacity > 0 else 0.0
        supply = wf.normal_supply(capacity, p_supply, wb)
        prev = wq.world_good(state, g)
        output = made + p_supply
        short = (prev.short_months if prev else 0) + 1 if output < SHORT * demand else 0
        history = (*(prev.prices if prev else ()), prices[g])[-MONTHS:]
        goods_out.append(
            WorldGood(
                good=g,
                turn=turn,
                capacity=capacity,
                supply=supply,
                demand=demand,
                player_supply=p_supply,
                player_demand=p_demand,
                factor=wf.balance_factor(demand, supply, wb),
                prices=history,
                contracted=contracted[g],
                output=output,
                short_months=short,
            )
        )

    # Facilities run, mothball, restart and close.
    revenue: dict[int, Fraction] = {}
    cogs: dict[int, Fraction] = {}
    fixed: dict[int, float] = {}
    depreciation: dict[int, int] = {}
    ran: list[WorldFacility] = []
    factors = {g: wq.factor(state, g) for g in wd.all_goods(data)}  # last month's
    costs = _Costs(state, balance, data)
    to_mothball, to_restart = _turning(facilities, alive, prices, factors, costs, wb)
    for f in facilities:
        if f.status in ("building", "closed") or f.company_id not in alive:
            ran.append(f)
            continue
        lr = costs.long_run(f.good)
        cash_cost = costs.cash_cost(f)
        spot = prices[f.good]
        share = 1.0 if f.status == "live" else wb.mothball_fixed
        fixed[f.company_id] = fixed.get(f.company_id, 0.0) + f.capacity * lr * wb.fixed_share * (
            share / MONTHS
        )
        dep = min(
            f.capex_cents - f.depreciated_cents,
            round(Fraction(f.capex_cents, wb.life_years * MONTHS)),
        )
        changes: dict[str, Any] = {}  # M45: one replace a facility, the same new values
        if dep > 0:
            depreciation[f.company_id] = depreciation.get(f.company_id, 0) + dep
            changes["depreciated_cents"] = f.depreciated_cents + dep
        if f.status == "live":
            output = f.capacity * utilisation[f.good] / MONTHS
            revenue[f.company_id] = revenue.get(f.company_id, Fraction()) + exact(output) * exact(
                spot
            )
            made_cost = exact(output) * exact(cash_cost)
            cogs[f.company_id] = cogs.get(f.company_id, Fraction()) + made_cost
            below = f.below_months + 1 if losing(spot, cash_cost, factors[f.good], wb) else 0
            changes.update(output=output, below_months=below)
            if below >= wb.mothball_months and f.id in to_mothball:
                changes.update(
                    status="mothballed",
                    mothballed_turn=turn,
                    output=0.0,
                    below_months=0,
                    above_months=0,
                )
                news.append(_move("mothball", names[f.company_id], f, data, "mothballs"))
        else:  # mothballed
            above = f.above_months + 1 if winning(spot, cash_cost, factors[f.good], wb) else 0
            changes["above_months"] = above
            if above >= wb.restart_months and f.id in to_restart:
                changes.update(status="live", mothballed_turn=None, above_months=0)
                news.append(_move("restart", names[f.company_id], f, data, "restarts"))
            elif f.mothballed_turn is not None and turn - f.mothballed_turn >= wb.close_months:
                changes.update(status="closed", closed_turn=turn)
                news.append(_move("close", names[f.company_id], f, data, "closes"))
        ran.append(replace(f, **changes) if changes else f)

    state = state.evolve(world_facilities=tuple(ran), world_goods=tuple(goods_out))
    state, entries, failed = _books(
        state, balance, data, balances, revenue, cogs, fixed, depreciation
    )
    news += failed
    return state, entries, news


class _Costs:
    """`wq.long_run_usd` and `wq.cash_cost_usd` for one month's state, the long run once a
    good and the power index once a region (M45: asked three times for each of 800+
    facilities a month; the same functions of the state, so the same values)."""

    def __init__(self, state: GameState, balance: Balance, data: GameData) -> None:
        self._state, self._balance, self._data = state, balance, data
        self._long_run: dict[str, float] = {}
        self._power: dict[str, float] = {}

    def long_run(self, good: str) -> float:
        lr = self._long_run.get(good)
        if lr is None:
            lr = self._long_run[good] = wq.long_run_usd(
                self._state, good, self._balance, self._data
            )
        return lr

    def cash_cost(self, f: WorldFacility) -> float:
        index = self._power.get(f.region)
        if index is None:
            index = self._power[f.region] = wq.power_index(self._state, f.region, self._data)
        return wf.unit_cash_cost(self.long_run(f.good), f.cost, index, self._balance.world)


def losing(spot: float, cash_cost: float, factor: float, wb: WorldBalance) -> bool:
    """A month toward mothballing: spot under the cash cost in a market not short by the hurdle
    (last month's factor under 1 + hurdle). A producer does not idle a plant the market is
    short of, whatever M17's seeded path says (M28 decision)."""
    return spot < cash_cost and factor < 1 + wb.hurdle


def winning(spot: float, cash_cost: float, factor: float, wb: WorldBalance) -> bool:
    """A month toward restarting: spot over the cash cost x (1 + hurdle), or a market short by
    the hurdle (factor at least 1 + hurdle)."""
    # money-exact: estimate: unit price against unit cash cost, only compared
    return spot > cash_cost * (1 + wb.hurdle) or factor >= 1 + wb.hurdle


def _turning(
    facilities: list[WorldFacility],
    alive: set[int],
    prices: Mapping[str, float],
    factors: Mapping[str, float],
    costs: _Costs,
    wb: WorldBalance,
) -> tuple[set[int], set[int]]:
    """The one facility a good that mothballs this month (the dearest of those past
    `mothball_months` under cost) and the one that restarts (the cheapest past
    `restart_months` over cost x (1 + hurdle)): a market turns plant by plant (M28 decision),
    not all at once."""
    down: dict[str, WorldFacility] = {}
    up: dict[str, WorldFacility] = {}
    for f in facilities:
        if f.company_id not in alive or f.status not in ("live", "mothballed"):
            continue
        cost = costs.cash_cost(f)
        spot = prices[f.good]
        factor = factors[f.good]
        if (
            f.status == "live"
            and losing(spot, cost, factor, wb)
            and f.below_months + 1 >= wb.mothball_months
        ):
            best = down.get(f.good)
            if best is None or (f.cost, -f.id) > (best.cost, -best.id):
                down[f.good] = f
        if (
            f.status == "mothballed"
            and winning(spot, cost, factor, wb)
            and f.above_months + 1 >= wb.restart_months
        ):
            best = up.get(f.good)
            if best is None or (f.cost, f.id) < (best.cost, best.id):
                up[f.good] = f
    return {f.id for f in down.values()}, {f.id for f in up.values()}


def _country(data: GameData, country: str) -> str:
    assert data.countries is not None
    return data.countries.country(country).label


def _move(kind: str, name: str, f: WorldFacility, data: GameData, verb: str) -> Item:
    return Item(
        kind,  # type: ignore[arg-type]
        f"{name} {verb} a {wd.label(data, f.good)} facility in {_country(data, f.country)}",
        f.company_id,
        region=f.region,
        good=f.good,
    )


def _books(
    state: GameState,
    balance: Balance,
    data: GameData,
    balances: Mapping[tuple[int, AccountCode, CurrencyCode], Cents],
    revenue: Mapping[int, Fraction],
    cogs: Mapping[int, Fraction],
    fixed: Mapping[int, float],
    depreciation: Mapping[int, int],
) -> tuple[GameState, list[LedgerEntry], list[Item]]:
    wb = balance.world
    turn = state.turn
    # money-exact: ratio: a monthly interest rate
    rate = (macro.base_rate(state, data) / PERCENT + wb.interest_spread) / MONTHS
    entries: list[LedgerEntry] = []
    news: list[Item] = []
    records: list[ChainCompany] = []
    for rec in state.chain_companies:
        company = state.company(rec.company_id)
        if not company.alive:
            records.append(rec)
            continue
        cid = rec.company_id
        foundry = any(f.good == FOUNDRY_GOOD for f in state.world_facilities if f.company_id == cid)
        rev = round(revenue.get(cid, Fraction()) * wq.CENTS)
        cost = round(cogs.get(cid, Fraction()) * wq.CENTS)
        fix = round(fixed.get(cid, 0.0) * wq.CENTS)
        debt = -account_balance(balances, cid, DEBT)
        interest = times(max(0, debt), rate)
        dep = depreciation.get(cid, 0)
        net = rev - cost - fix - interest
        lines = [
            ledger_line(CASH, net),
            ledger_line(FOUNDRY_SALES if foundry else COMMODITY_REVENUE, -rev),
            ledger_line(COGS, cost),
            ledger_line(GENERAL_ADMIN, fix),
            ledger_line(INTEREST, interest),
            ledger_line(DEPRECIATION, dep),
            ledger_line(ACCUMULATED_DEPRECIATION, -dep),
        ]
        kept = tuple(x for x in lines if x.amount)
        if len(kept) >= 2:
            entries.append(LedgerEntry(turn, cid, f"{company.name}: the month's operations", kept))
        ebitda = (*rec.ebitda, rev - cost - fix)[-MONTHS:]
        costs = cost + fix + interest
        cash = account_balance(balances, cid, CASH) + net
        year_ebitda = sum(ebitda) * MONTHS // max(1, len(ebitda))
        insolvent = 0
        if cash < 0:
            plant = account_balance(balances, cid, PPE) + account_balance(
                balances, cid, ACCUMULATED_DEPRECIATION
            )
            # money-exact: estimate: a borrowing limit, rounded once where compared
            limit = max(wb.max_leverage * max(0, year_ebitda), wb.asset_lending * max(0, plant))
            room = round(limit) - (debt - cash)
            if rec.is_other or room >= 0:
                entries.append(_borrow(turn, cid, company.name, -cash))
            else:
                insolvent = rec.insolvent_months + 1
        elif debt > 0 and cash > exact(wb.repay_cash_months) * costs:
            repay = min(debt, cash - times(costs, wb.repay_cash_months))
            if repay > 0:
                entries.append(_borrow(turn, cid, company.name, -repay))
        rec = replace(
            rec,
            revenue_cents=rev,
            costs_cents=costs,
            ebitda=ebitda,
            insolvent_months=insolvent,
        )
        if insolvent >= wb.insolvent_months:
            state = with_company(state, replace(company, failed_turn=turn))
            state = state.evolve(
                world_facilities=tuple(
                    replace(f, status="closed", closed_turn=turn, output=0.0)
                    if f.company_id == cid and f.status != "closed"
                    else f
                    for f in state.world_facilities
                ),
            )
            news.append(Item("failure", f"{company.name} fails and closes its plants", cid))
        records.append(rec)
    return state.evolve(chain_companies=tuple(records)), entries, news


def _borrow(turn: int, cid: int, name: str, amount: int) -> LedgerEntry:
    """Draw (positive) or repay (negative) debt."""
    memo = f"{name}: {'borrows' if amount > 0 else 'repays debt'} (41.1)"
    return LedgerEntry(turn, cid, memo, (ledger_line(CASH, amount), ledger_line(DEBT, -amount)))
