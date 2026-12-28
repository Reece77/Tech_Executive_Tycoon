"""Scale previews of a bank: a charter and a partner bank (docs/formulas.md 72.2, 72.5, M78).

A bank's profit and its parent's cash are different things, and the preview shows both. The
parent takes the accounts' fees and pays their hosting every month; the interest is the bank's,
which keeps it as capital and pays up at most `dividend_share` of it each December; and a bank
that grows needs more capital, which only the parent can put in. So the cash a charter needs is
the parent's: the fee, the opening capital, the capital its growth asks for and the hosting,
until December's dividends cover them.

Today's policy rate, loan losses and rules hold throughout; no run and no stress test is drawn.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final

from simcore.kernel.money import times

from tst.sim.calendar import turn_to_ym
from tst.sim.data_models import Balance, GameData
from tst.sim.errors import FinservRuleError
from tst.sim.facilities.compute import home_region_of
from tst.sim.finserv import actions as fa
from tst.sim.finserv import banks, demand, gates
from tst.sim.finserv.config import series_at
from tst.sim.finserv.data import MONTHS, PCT, file, year_at
from tst.sim.finserv.models import Bank
from tst.sim.geo.formulas import price_ratio
from tst.sim.ledger import CASH
from tst.sim.products import phases
from tst.sim.rng import RngFactory
from tst.sim.scaleview import market
from tst.sim.scaleview.preview import Project, Smaller, short_money
from tst.sim.state import GameState

if TYPE_CHECKING:
    from tst.sim.platforms.phase import Effects
    from tst.sim.products.phases import MarketOutcome

FEE_MONTHS = 120  # tunable-exempt: 72.5: a charter's fee is spread over ten years
SPECIAL = (6, 12)  # tunable-exempt: the months a bank's stress test and dividend fall in

UNSTRESSED: Final = 10**18  # tunable-exempt: a size no bank has, so none is stress-tested


@dataclass(slots=True)
class _Path:
    """The parent's cash and what the business earns, month by month."""

    capital: list[float]
    cash: list[float]  # fees and dividends less hosting
    earned: list[float]  # fees less hosting, and the bank's profit
    accounts: list[float]
    deposits: list[int]


def _quiet(balance: Balance) -> Balance:
    """The balance with no runs and no stress tests: the preview draws nothing."""
    fb = balance.finserv
    bank = fb.bank.model_copy(
        update={
            "run": fb.bank.run.model_copy(update={"chance": 0.0}),
            "stress": fb.bank.stress.model_copy(update={"size_cents": UNSTRESSED}),
        }
    )
    return balance.model_copy(update={"finserv": fb.model_copy(update={"bank": bank})})


def _ordinary(turn: int) -> int:
    """This month, or the one before when this one is a bank's stress test or dividend month."""
    return turn - 1 if turn_to_ym(turn)[1] in SPECIAL else turn


def risk_weight(balance: Balance, data: GameData) -> float:
    """Risk-weighted assets a dollar of deposits once a bank has lent its share."""
    kinds = {k.key: k for k in file(data).banking.loan_kinds}
    bb = balance.finserv.bank
    mix = sum(float(share * kinds[k].risk_weight) for k, share in bb.loan_mix.items())
    return mix * bb.loan_to_deposit


def growth(state: GameState, region: str, balance: Balance, data: GameData) -> float:
    """The region's accounts' growth over the last year, as anyone can count them."""
    cat, seg = balance.finserv.banking_category, banks.CONSUMER
    ago = state.evolve(turn=state.turn - MONTHS)
    then = demand.addressable(ago, region, cat, seg, balance, data)
    now = demand.addressable(state, region, cat, seg, balance, data)
    return now / then - 1.0 if then > 0 else 0.0


def _fees(state: GameState, company: int, data: GameData) -> float:
    """The accounts' fees less their hosting this month."""
    hosting, _ = phases.product_costs(state, company, data)
    return float(phases.projected_revenue(state, company) - hosting)


def _play(
    state: GameState,
    company: int,
    region: str,
    product_id: int,
    balance: Balance,
    data: GameData,
    rate: float,
    months: int,
) -> tuple[_Path, GameState]:
    """The bank in `state` and its line, played on today's terms with a parent that keeps it at
    the capital its lending will need."""
    b = _quiet(balance)
    weight = risk_weight(balance, data)
    seed = RngFactory(0)
    path = _Path([], [], [], [], [])

    def effects(s: GameState) -> Effects | None:
        return gates.effects(None, s, balance, data)

    def settle(s: GameState, _month: MarketOutcome) -> GameState:
        bank = s.finserv.bank_in(company, region)
        fees = _fees(s, company, data)
        if bank is None or bank.status not in banks.LIVE:
            path.capital.append(0.0)
            path.cash.append(fees)
            path.earned.append(fees)
        elif bank.status == "partner":
            bank, entries = banks.partner_month(s, bank, balance, data)
            share = sum(x.amount for e in entries for x in e.lines if x.account == CASH)
            path.capital.append(0.0)
            path.cash.append(fees + share)
            path.earned.append(fees + share)
        else:
            month = s.evolve(turn=_ordinary(s.turn))
            before = bank.equity_cents
            bank, _, _, _ = banks.chartered_month(month, bank, seed, b, data)
            profit = bank.equity_cents - before
            paid = 0
            if len(path.cash) % MONTHS == MONTHS - 1:
                bank, paid = banks.december_dividend(month, bank, b, data)
                bank = replace(bank, year_profit_cents=0)
            asked = banks.requirement(bank, s.turn, data, balance) * weight
            top_up = max(0, times(bank.deposits_cents, asked) - bank.equity_cents)
            bank = replace(
                bank,
                reserves_cents=bank.reserves_cents + top_up,
                capital_in_cents=bank.capital_in_cents + top_up,
            )
            path.capital.append(float(top_up))
            path.cash.append(fees + paid)
            path.earned.append(fees + profit)
        path.accounts.append(market.customers(s, product_id))
        path.deposits.append(bank.deposits_cents if bank is not None else 0)
        return fa.with_bank(s, bank) if bank is not None else s

    states = market.play(state, months, balance, data, effects, settle, rate)
    return path, states[-1] if states else state


@dataclass(frozen=True, slots=True)
class Account:
    """An average account a month, over the segments as the market splits (cents)."""

    fee: float
    hosting: float
    interest: float  # at the year's margin, the part this kind of bank keeps
    deposits: float

    @property
    def margin(self) -> float:
        return self.fee - self.hosting + self.interest


def average_account(
    line: market.Line, region: str, share: float, balance: Balance, data: GameData
) -> Account:
    """What an account of the line leaves at its prices, keeping `share` of the interest."""
    state = line.state
    home = home_region_of(state, balance, data)
    category = data.category(balance.finserv.banking_category)
    nim = series_at(file(data).banking.nim, year_at(state.turn)) / PCT
    index = float(price_ratio(region, home, data, category.key))
    pid = line.product.id
    prices = {x.segment: x.price_cents or 0 for x in state.segments_of(pid)}
    prices |= {x.segment: x.price_cents or 0 for x in state.regional_segments_of(pid)}
    size = fees = hosting = interest = held = 0.0
    for m in category.markets:
        n = demand.addressable(state, region, category.key, m.segment, balance, data)
        deposits = banks.balance_per_account(state, m.segment, region, balance, data)
        size += n
        # money-exact: estimate: a preview's average account, only shown, never posted
        fees += n * prices.get(m.segment, 0)
        # money-exact: estimate: a preview only shown, never posted
        hosting += n * m.hosting_cents * index
        # money-exact: estimate: a preview only shown, never posted
        interest += n * deposits * nim * share / MONTHS
        # money-exact: estimate: a preview only shown, never posted
        held += n * deposits
    if size <= 0:
        return Account(0.0, 0.0, 0.0, 0.0)
    # money-exact: estimate: a preview only shown, never posted
    return Account(fees / size, hosting / size, interest / size, held / size)


def charter_deposits_cents(
    state: GameState, region: str, balance: Balance, data: GameData
) -> int | None:
    """D* (72.5): the deposits at which a charter earns more than a partner bank's share: its
    fee over ten years and its opening capital at the policy rate, against the rest of the
    margin less the capital that lending ties up. None: never, at today's margin."""
    bb = balance.finserv.bank
    nim = series_at(file(data).banking.nim, year_at(state.turn)) / PCT
    r = max(0.0, banks.rate_fraction(state, region, balance, data))
    rule = file(data).banking.rule_at(state.turn)
    tied = (rule.cet1_min + rule.buffer) / PCT * risk_weight(balance, data) * r
    left = nim * (1.0 - bb.partner_share) - tied
    if left <= 0:
        return None
    # money-exact: estimate: a threshold shown to the player, never posted
    yearly = bb.charter_fee_cents * MONTHS / FEE_MONTHS + bb.charter_capital_cents * r
    return round(yearly / left)


def _line(
    state: GameState, company: int, region: str, balance: Balance, data: GameData
) -> tuple[market.Line, str, float]:
    home = home_region_of(state, balance, data)
    line = market.with_line(
        state, company, balance.finserv.banking_category, region, home, balance, data
    )
    pb = balance.scaleview.preview
    if line.new:
        cost = float(pb.new_line_marketing_cents)
        return (
            line,
            "You have no banking line yet: this assumes a new one as good as the average on sale, "
            f"with {short_money(cost)} of marketing a month.",
            cost,
        )
    return line, f"{line.product.name} as it is today, at its price there.", 0.0


def _with(state: GameState, bank: Bank | None, company: int, region: str) -> GameState:
    """The state with `bank` as the company's only bank in the region."""
    rest = tuple(
        b for b in state.finserv.banks if not (b.company_id == company and b.region == region)
    )
    here = (bank,) if bank is not None else ()
    return state.evolve(finserv=replace(state.finserv, banks=(*rest, *here)))


def _new_bank(state: GameState, company: int, region: str, status: str, balance: Balance) -> Bank:
    bb = balance.finserv.bank
    opening = bb.charter_capital_cents if status == "chartered" else 0
    return Bank(
        id=state.finserv.next_id(),
        company_id=company,
        region=region,
        status=status,
        applied_turn=state.turn,
        charter_turn=state.turn,
        beta=bb.default_beta,
        loan_to_deposit=bb.loan_to_deposit,
        securities_share=bb.securities_share,
        duration=bb.default_duration,
        reserves_cents=opening,
        capital_in_cents=opening,
    )


def _raise_fees(each: Account) -> str:
    """The fees at which an account that loses money would not."""
    if each.margin > 0 or each.fee <= 0:
        return ""
    # money-exact: ratio: a share, not an amount
    higher = (each.hosting - each.interest) / each.fee
    return f" At these fees each account loses money: they would have to be {higher:.1f}x."


def _limit(line: market.Line) -> float:
    return market.market_size(line.state)


def partner(
    state: GameState, company: int, region: str, balance: Balance, data: GameData
) -> Project:
    """A partner bank: no charter, no capital, a share of the interest."""
    if region not in data.region_keys:
        raise FinservRuleError(f"unknown region {region!r}")
    line, assumed, marketing = _line(state, company, region, balance, data)
    bank = _new_bank(state, company, region, "partner", balance)
    pb = balance.scaleview.preview
    rate = growth(state, region, balance, data)
    path, _ = _play(
        _with(line.state, bank, company, region),
        company,
        region,
        line.product.id,
        balance,
        data,
        rate,
        pb.horizon_months,
    )
    bb = balance.finserv.bank
    each = average_account(line, region, bb.partner_share, balance, data)
    label = data.region(region).label
    return Project(
        kind="partner_bank",
        title=f"A partner bank in {label}",
        unit="accounts",
        fixed_cents=marketing,
        margin_cents=each.margin,
        limit=_limit(line),
        limit_label="everyone who banks there",
        expected=max(path.accounts, default=0.0),
        capex_cents=0,
        flows=tuple((0.0, marketing, x) for x in path.cash),
        assumptions=(
            f"No capital and no charter: the partner passes on {bb.partner_share:.0%} of the "
            "interest your customers' deposits earn.",
            assumed,
            f"An average account pays {short_money(each.fee)} a month and brings "
            f"{short_money(each.interest)} of interest, against {short_money(each.hosting)} of "
            f"hosting.{_raise_fees(each)}",
            f"Today's rates and rivals; accounts in the region grow {rate:+.1%} a year.",
        ),
    )


def charter(
    state: GameState, company: int, region: str, balance: Balance, data: GameData
) -> Project:
    """A charter: the parent's cash, against what the business earns (module docstring)."""
    if region not in data.region_keys:
        raise FinservRuleError(f"unknown region {region!r}")
    here = state.finserv.bank_in(company, region)
    if here is not None and here.status in ("applying", "chartered"):
        raise FinservRuleError("the company already has a bank or an application there")
    line, assumed, marketing = _line(state, company, region, balance, data)
    bb = balance.finserv.bank
    pb = balance.scaleview.preview
    rate = growth(state, region, balance, data)
    wait = fa.charter_months(state, region, balance, data)
    months = pb.horizon_months
    bank = _new_bank(state, company, region, "chartered", balance)
    args = (company, region, line.product.id, balance, data, rate)
    # what the partner bank it already has would do anyway is not the charter's
    old = here if here is not None and here.status == "partner" else None
    base = _play(_with(line.state, old, company, region), *args, months)[0] if old else None
    # while the regulator decides, the line ages as it does today (a brand nobody markets fades)
    _, opened = _play(_with(line.state, old, company, region), *args, wait)
    with_it, _ = _play(_with(opened, bank, company, region), *args, months - wait)
    before_cash = base.cash if base else [0.0] * months
    before_earned = base.earned if base else [0.0] * months
    cash = [*before_cash[:wait], *with_it.cash]
    earned = [*before_earned[:wait], *with_it.earned]
    capital = [*([0.0] * wait), *with_it.capital]
    opening = float(bb.charter_fee_cents + bb.charter_capital_cents)
    capital[0] += opening
    # money-exact: estimate: a preview only shown, never posted
    fixed = marketing + bb.charter_fee_cents / FEE_MONTHS
    each = average_account(line, region, 1.0, balance, data)
    shared = average_account(line, region, bb.partner_share, balance, data)
    asked = banks.requirement(bank, state.turn, data, balance) * risk_weight(balance, data)
    label = data.region(region).label
    star = charter_deposits_cents(state, region, balance, data)
    better = (
        f"Above {short_money(star)} of deposits a charter earns more than a partner bank's share."
        if star is not None
        else "At today's margin a partner bank earns more at any size."
    )
    smaller = (
        ()
        if old is not None
        else (
            Smaller(
                "partner_bank",
                "Start with a partner bank",
                f"No capital: it passes on {bb.partner_share:.0%} of the interest."
                f"{_raise_fees(shared)} {better}",
            ),
        )
    )
    return Project(
        kind="charter",
        title=f"A bank charter in {label}",
        unit="accounts",
        fixed_cents=fixed,
        margin_cents=each.margin,
        limit=_limit(line),
        limit_label="everyone who banks there",
        expected=max(with_it.accounts, default=0.0),
        capex_cents=round(sum(capital)),
        flows=tuple(
            (k, marketing, c - b) for k, c, b in zip(capital, cash, before_cash, strict=True)
        ),
        earned=tuple(0.0 if i < wait else e - marketing for i, e in enumerate(earned)),
        assumptions=(
            f"The regulator decides in about {wait} months. {better}",
            assumed,
            f"An average account costs you {short_money(each.hosting)} a month in hosting "
            f"against a fee of {short_money(each.fee)}, from your cash. It earns the bank "
            f"{short_money(each.interest)} of interest.",
            f"The bank keeps that interest. Each December it may pay up {bb.dividend_share:.0%} of "
            "the year's profit.",
            f"Each account holds {short_money(each.deposits)} of deposits, and the bank needs "
            f"{short_money(each.deposits * asked)} of capital for it, "
            "which is yours to put in as it grows.",
            f"Today's rates, losses and rivals; accounts in the region grow {rate:+.1%} a year.",
        ),
        smaller=smaller,
    )
