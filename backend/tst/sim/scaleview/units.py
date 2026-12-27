"""The businesses a company owns beside its own, and what they can do for it (docs/formulas.md
72.5, M78): its chartered banks, its insurer and the subsidiaries it controls.

Everything here reads public or displayed numbers: a bank's own books, a subsidiary's displayed
value range (28.1), never a true value. A dividend, a stake or a sale is a balanced entry.

**Dividends.** A bank's capital above its requirement comes up freely. Inside its buffer its
regulator must approve, and allows a share of the last year's profit that falls as the buffer
does. A subsidiary pays its cash above `runway.dividend.keep_months` of its own costs.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from fractions import Fraction
from typing import Final, Literal

from simcore.kernel.money import BP_DENOMINATOR, exact, times

from tst.sim.actions.hiring import Outcome, spend_energy
from tst.sim.data_models import Balance, GameData
from tst.sim.errors import ScaleRuleError
from tst.sim.finance import debt
from tst.sim.finserv import banks, insurance
from tst.sim.finserv.data import file as finserv_file
from tst.sim.finserv.models import Bank, BankMonth, InsuranceMonth, Insurer
from tst.sim.ledger import (
    CASH,
    COMMON_EQUITY,
    DISPOSAL,
    INVESTMENT_SUBSIDIARIES,
    LedgerBalances,
    LedgerEntry,
    account_balance,
    ledger_line,
)
from tst.sim.log import LogItem, inbox_item
from tst.sim.state import GameState, owner_at

type UnitKind = Literal["bank", "insurer", "subsidiary"]
YEAR: Final = 12  # tunable-exempt: months a year
LINK: Final = "finance"


@dataclass(frozen=True, slots=True)
class UnitDividend:
    """Bring a unit's cash up to its owner now (72.5)."""

    actor_id: int
    unit_kind: UnitKind
    unit_id: int
    amount_cents: int
    kind: Literal["unit_dividend"] = "unit_dividend"


@dataclass(frozen=True, slots=True)
class SellBankStake:
    """Sell part of a bank to outside holders, keeping control (72.5)."""

    actor_id: int
    bank_id: int
    stake_bp: int
    kind: Literal["sell_bank_stake"] = "sell_bank_stake"


@dataclass(frozen=True, slots=True)
class SellUnit:
    """Sell a bank or a subsidiary outright (72.5)."""

    actor_id: int
    unit_kind: UnitKind
    unit_id: int
    kind: Literal["sell_unit"] = "sell_unit"


type UnitAction = UnitDividend | SellBankStake | SellUnit
ACTION_TYPES: Final[dict[str, type]] = {
    "unit_dividend": UnitDividend,
    "sell_bank_stake": SellBankStake,
    "sell_unit": SellUnit,
}


@dataclass(frozen=True, slots=True)
class Unit:
    kind: UnitKind
    id: int
    name: str
    owner_id: int  # whose cash its dividends and its price reach
    profit_cents: int  # its last `runway.profit_months` months together
    year_profit_cents: int
    value_cents: int  # the whole of it
    share_bp: int  # the part its owner holds

    @property
    def profitable(self) -> bool:
        return self.profit_cents > 0

    @property
    def held_cents(self) -> int:
        return times(self.value_cents, Fraction(self.share_bp, BP_DENOMINATOR))


# --- What a company owns --------------------------------------------------------------------


def _last[M: (BankMonth, InsuranceMonth)](rows: Iterable[M], turn: int, months: int) -> list[M]:
    """The last `months` completed months: this one's is there once phase 7 has booked it."""
    return sorted((m for m in rows if m.turn >= turn - months), key=lambda m: m.turn)[-months:]


def _bank_months(state: GameState, bank_id: int, months: int) -> list[BankMonth]:
    rows = (m for m in state.finserv.bank_months if m.bank_id == bank_id)
    return _last(rows, state.turn, months)


def _bank_profit(state: GameState, bank_id: int, months: int) -> int:
    return sum(m.profit_cents for m in _bank_months(state, bank_id, months))


def _insurer_profit(state: GameState, company: int, months: int) -> int:
    rows = (m for m in state.finserv.insurance_months if m.company_id == company)
    return sum(
        m.premiums_cents - m.claims_cents + m.investment_income_cents
        for m in _last(rows, state.turn, months)
    )


def bank_value_cents(profit_cents: int, equity_cents: int, balance: Balance) -> int:
    """What a buyer pays for the whole of a bank (or an insurer): a multiple of the last year's
    profit, held between a floor and a cap on its equity."""
    sb = balance.scaleview.runway.sale
    equity = max(0, equity_cents)
    low, high = times(equity, sb.book_floor), times(equity, sb.book_cap)
    return min(high, max(low, times(max(0, profit_cents), sb.earnings_multiple)))


def _bank_unit(state: GameState, bank: Bank, balance: Balance, data: GameData) -> Unit:
    rb = balance.scaleview.runway
    year = _bank_profit(state, bank.id, YEAR)
    return Unit(
        kind="bank",
        id=bank.id,
        name=f"Your bank in {data.region(bank.region).label}",
        owner_id=bank.company_id,
        profit_cents=_bank_profit(state, bank.id, rb.profit_months),
        year_profit_cents=year,
        value_cents=bank_value_cents(year, bank.equity_cents, balance),
        share_bp=BP_DENOMINATOR - bank.minority_bp,
    )


def units(
    state: GameState, company: int, balances: LedgerBalances, balance: Balance, data: GameData
) -> tuple[Unit, ...]:
    """Every business the company owns beside its own (module docstring); for the player's company,
    the group's subsidiaries too."""
    from tst.sim.group import capital, subsidiaries

    rb = balance.scaleview.runway
    out = [
        _bank_unit(state, b, balance, data)
        for b in state.finserv.banks
        if b.company_id == company and b.status == "chartered"
    ]
    insurer = state.finserv.insurer_of(company)
    if insurer is not None and any(x.status == "active" for x in insurer.licences):
        year = _insurer_profit(state, company, YEAR)
        out.append(
            Unit(
                kind="insurer",
                id=insurer.id,
                name="Your insurer",
                owner_id=company,
                profit_cents=_insurer_profit(state, company, rb.profit_months),
                year_profit_cents=year,
                value_cents=bank_value_cents(year, insurer.own_funds_cents, balance),
                share_bp=BP_DENOMINATOR,
            )
        )
    if company == state.player.id:
        for cid in subsidiaries.subsidiaries(state):
            held = owner_at(state, cid)
            if held is None:
                continue
            sub = state.company(cid)
            out.append(
                Unit(
                    kind="subsidiary",
                    id=cid,
                    name=sub.name,
                    owner_id=held.owner_id,
                    profit_cents=sum(sub.op_history[-rb.profit_months :]),
                    year_profit_cents=sum(sub.op_history[-YEAR:]),
                    value_cents=max(0, capital.value_cents(state, cid, balances, balance, data)),
                    share_bp=held.stake_at(),
                )
            )
    return tuple(out)


def loan_base_cents(found: tuple[Unit, ...]) -> int:
    """What a unit loan is secured on: the owner's part of every unit's value."""
    return sum(u.held_cents for u in found)


# --- Dividends ------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Payable:
    """The most a unit can pay its owners now, whether its regulator must approve it, and why
    nothing more comes."""

    amount_cents: int
    approval: str | None = None
    problem: str | None = None


def bank_payable(state: GameState, bank: Bank, balance: Balance, data: GameData) -> Payable:
    """Module docstring. Never under the minimum, its charter capital, or while frozen (64.1)."""
    regulator = finserv_file(data).regulators.bank[bank.region].name
    if bank.frozen_until is not None and state.turn <= bank.frozen_until:
        return Payable(0, problem=f"{regulator} has frozen its dividends after a stress test")
    rwa = banks.rwa_cents(bank, data)
    need = banks.requirement(bank, state.turn, data, balance)
    room = min(
        bank.reserves_cents,
        bank.equity_cents - balance.finserv.bank.charter_capital_cents,
    )
    free = bank.equity_cents - times(rwa, need)
    if room <= 0:
        return Payable(0, problem="it keeps at least its charter capital and its reserves")
    if free > 0:
        return Payable(min(free, room))
    low = banks.minimum(state.turn, data)
    # money-exact: ratio (the capital buffer left)
    left = (banks.ratio(bank, data) - low) / (need - low) if need > low else 0.0
    if left <= 0:
        return Payable(0, problem="it is at its capital minimum: nothing may come up")
    steps = balance.scaleview.runway.dividend.steps
    step = steps[min(len(steps) - 1, int(left * len(steps)))]
    months = _bank_months(state, bank.id, YEAR)
    paid = 0
    if months:  # what left its capital in those months beyond its profit went to its owners
        earned = sum(m.profit_cents for m in months[1:])
        paid = max(0, months[0].cet1_cents + earned - bank.equity_cents)
    allowed = times(max(0, sum(m.profit_cents for m in months)), step) - paid
    amount = min(allowed, room, bank.equity_cents - times(rwa, low))
    if amount <= 0:
        return Payable(
            0, problem=f"{regulator} allows no more this year while its capital is in the buffer"
        )
    return Payable(amount, approval=f"{regulator} approves {step:.0%} of the last year's profit")


def _insurer_payable(
    state: GameState, insurer: Insurer, balance: Balance, data: GameData
) -> Payable:
    spare = insurer.own_funds_cents - insurance.required_cents(state, insurer, balance, data)
    if spare <= 0:
        return Payable(0, problem="it has no own funds above the solvency rules")
    return Payable(min(spare, insurer.investments_cents))


def _subsidiary_payable(
    state: GameState, company_id: int, balances: LedgerBalances, balance: Balance, data: GameData
) -> Payable:
    from tst.sim.mna.deals import monthly_costs_cents

    costs = monthly_costs_cents(state, company_id, balance, data)
    keep = times(costs, balance.scaleview.runway.dividend.keep_months)
    spare = account_balance(balances, company_id, CASH) - keep
    if spare <= 0:
        return Payable(0, problem="it has no cash above a month of its own costs")
    return Payable(spare)


def payable(
    state: GameState, unit: Unit, balances: LedgerBalances, balance: Balance, data: GameData
) -> Payable:
    """The most the unit pays all its owners now; its owner's share is `share_bp` of it."""
    if unit.kind == "bank":
        bank = state.finserv.bank(unit.id)
        assert bank is not None
        return bank_payable(state, bank, balance, data)
    if unit.kind == "insurer":
        insurer = state.finserv.insurer_of(unit.owner_id)
        assert insurer is not None
        return _insurer_payable(state, insurer, balance, data)
    return _subsidiary_payable(state, unit.id, balances, balance, data)


# --- Prices ---------------------------------------------------------------------------------


def stake_price_cents(unit: Unit, stake_bp: int, balance: Balance) -> int:
    """A minority stake in a bank: its share of the value less the minority discount."""
    cut = 1 - exact(balance.scaleview.runway.sale.minority_discount)
    return times(unit.value_cents, Fraction(stake_bp, BP_DENOMINATOR) * cut)


def sale_price_cents(state: GameState, unit: Unit, balance: Balance, data: GameData) -> int:
    """The whole of what the owner holds: a bank at its value, a subsidiary at its public value,
    less the private discount if unlisted."""
    from tst.sim.mna import valuation

    if unit.kind == "subsidiary" and not valuation.is_listed(state, unit.id, data):
        return times(unit.held_cents, 1 - exact(balance.group.private_discount))
    return unit.held_cents


def most_stake_bp(bank: Bank, balance: Balance) -> int:
    """What can still be sold while keeping control."""
    most = round(exact(balance.scaleview.runway.sale.max_minority) * BP_DENOMINATOR)
    return max(0, most - bank.minority_bp)


# --- Actions --------------------------------------------------------------------------------


def _unit(
    state: GameState,
    actor_id: int,
    kind: UnitKind,
    unit_id: int,
    balances: LedgerBalances,
    balance: Balance,
    data: GameData,
) -> Unit:
    founder = state.founder_of(state.player.id)
    if founder is None or founder.id != actor_id:
        raise ScaleRuleError("only the founder decides this")
    found = units(state, state.player.id, balances, balance, data)
    unit = next((u for u in found if u.kind == kind and u.id == unit_id), None)
    if unit is None:
        raise ScaleRuleError("the company owns no such bank or subsidiary")
    return unit


def _spend(state: GameState, actor_id: int, what: str, balance: Balance) -> GameState:
    return spend_energy(state, actor_id, what, balance, cost=balance.scaleview.runway.energy)


def _pay_up(
    state: GameState, unit: Unit, amount: int, balance: Balance
) -> tuple[GameState, list[LedgerEntry], int]:
    """The books of `amount` paid to all a unit's owners: (state, entries, the owner's part)."""
    from tst.sim.mna.integration import dividend_entries

    mine = times(amount, Fraction(unit.share_bp, BP_DENOMINATOR))
    if unit.kind == "subsidiary":
        share = Fraction(unit.share_bp, BP_DENOMINATOR)
        return state, dividend_entries(state, unit.id, unit.owner_id, amount, share), mine
    fs = state.finserv
    if unit.kind == "insurer":
        state = state.evolve(
            finserv=replace(
                fs,
                insurers=tuple(
                    replace(i, investments_cents=i.investments_cents - amount)
                    if i.id == unit.id
                    else i
                    for i in fs.insurers
                ),
            )
        )
        lines = (ledger_line(CASH, amount), ledger_line(insurance.INVESTMENTS, -amount))
        return (
            state,
            [LedgerEntry(state.turn, unit.owner_id, "Dividend from the insurer", lines)],
            mine,
        )
    bank = fs.bank(unit.id)
    assert bank is not None
    paid = replace(
        bank,
        reserves_cents=bank.reserves_cents - amount,
        capital_in_cents=bank.capital_in_cents - amount,
    )
    state = state.evolve(
        finserv=replace(fs, banks=tuple(paid if b.id == bank.id else b for b in fs.banks))
    )
    e = LedgerEntry(
        state.turn, unit.owner_id, "Dividend from the bank", banks.dividend_lines(bank, amount)
    )
    return state, [e], mine


def unit_dividend(
    state: GameState,
    action: UnitDividend,
    balances: LedgerBalances,
    balance: Balance,
    data: GameData,
) -> Outcome:
    unit = _unit(state, action.actor_id, action.unit_kind, action.unit_id, balances, balance, data)
    most = payable(state, unit, balances, balance, data)
    if action.amount_cents <= 0:
        raise ScaleRuleError("choose an amount")
    if most.problem is not None:
        raise ScaleRuleError(f"no dividend: {most.problem}")
    if action.amount_cents > most.amount_cents:
        raise ScaleRuleError("that is more than it can pay now")
    state = _spend(state, action.actor_id, "unit_dividend", balance)
    state, entries, mine = _pay_up(state, unit, action.amount_cents, balance)
    log = inbox_item(
        state.turn,
        state.player.id,
        "unit_dividend",
        link_kind=LINK,
        unit=unit.name,
        amount_cents=mine,
        approval=f" {most.approval}." if most.approval else "",
    )
    return Outcome(state, tuple(entries), (log,))


def sell_bank_stake(
    state: GameState,
    action: SellBankStake,
    balances: LedgerBalances,
    balance: Balance,
    data: GameData,
) -> Outcome:
    unit = _unit(state, action.actor_id, "bank", action.bank_id, balances, balance, data)
    bank = state.finserv.bank(unit.id)
    assert bank is not None
    most = most_stake_bp(bank, balance)
    if not 0 < action.stake_bp <= most:
        raise ScaleRuleError(f"you keep control: at most {most / 100:.0f}% more can be sold")
    price = stake_price_cents(unit, action.stake_bp, balance)
    if price <= 0:
        raise ScaleRuleError("nobody pays for a stake in it today")
    state = _spend(state, action.actor_id, "sell_bank_stake", balance)
    fs = state.finserv
    sold = replace(bank, minority_bp=bank.minority_bp + action.stake_bp)
    state = state.evolve(
        finserv=replace(fs, banks=tuple(sold if b.id == bank.id else b for b in fs.banks))
    )
    pct = f"{action.stake_bp / 100:.0f}%"
    entry = LedgerEntry.transfer(
        turn=state.turn,
        entity_id=unit.owner_id,
        memo=f"Sold {pct} of the bank",
        debit=CASH,
        credit=COMMON_EQUITY,  # control is kept: an equity transaction (as 31.5)
        amount=price,
    )
    log = inbox_item(
        state.turn,
        state.player.id,
        "bank_stake_sold",
        link_kind=LINK,
        unit=unit.name,
        pct=pct,
        price_cents=price,
    )
    return Outcome(state, (entry,), (log,))


def _sell_bank(
    state: GameState, unit: Unit, price: int, balance: Balance, data: GameData
) -> tuple[GameState, list[LedgerEntry]]:
    """Its books and its accounts leave with it; the difference to 4930."""
    bank = state.finserv.bank(unit.id)
    assert bank is not None
    lines = (
        ledger_line(CASH, price),
        ledger_line(banks.DEPOSITS, bank.deposits_cents),
        ledger_line(banks.RESERVES, -bank.reserves_cents),
        ledger_line(banks.LOANS, -bank.loans_cents),
        ledger_line(banks.SECURITIES, -bank.securities_cents),
        ledger_line(DISPOSAL, bank.equity_cents - price),
    )
    gone = banks.emptied(bank, "sold")
    fs = state.finserv
    state = state.evolve(
        finserv=replace(fs, banks=tuple(gone if b.id == bank.id else b for b in fs.banks))
    )
    state = banks.lose_accounts(state, bank.company_id, bank.region, balance, data)
    kept = tuple(x for x in lines if x.amount)
    return state, [LedgerEntry(state.turn, unit.owner_id, "Bank sold", kept)]


def _sell_subsidiary(
    state: GameState, unit: Unit, price: int, balances: LedgerBalances, data: GameData
) -> tuple[GameState, list[LedgerEntry]]:
    from tst.sim.group.capital import hand_over
    from tst.sim.group.ownership import end_holding

    held = owner_at(state, unit.id)
    assert held is not None
    state, entries = end_holding(state, held, "sold", balances, data, price)
    if not entries:  # a holding without a record books its price against its investment
        entries = [
            LedgerEntry.transfer(
                turn=state.turn,
                entity_id=held.owner_id,
                memo=f"Sold {unit.name}",
                debit=CASH,
                credit=INVESTMENT_SUBSIDIARIES,
                amount=price,
            )
        ]
    return hand_over(state, held), entries


def sell_unit(
    state: GameState, action: SellUnit, balances: LedgerBalances, balance: Balance, data: GameData
) -> Outcome:
    unit = _unit(state, action.actor_id, action.unit_kind, action.unit_id, balances, balance, data)
    if unit.kind == "insurer":
        raise ScaleRuleError("an insurer is sold with its line, in a product deal")
    price = sale_price_cents(state, unit, balance, data)
    if price <= 0:
        raise ScaleRuleError("nobody pays for it today")
    state = _spend(state, action.actor_id, "sell_unit", balance)
    if unit.kind == "bank":
        state, entries = _sell_bank(state, unit, price, balance, data)
    else:
        state, entries = _sell_subsidiary(state, unit, price, balances, data)
    logs: list[LogItem] = [
        inbox_item(
            state.turn,
            state.player.id,
            "unit_sold",
            link_kind=LINK,
            unit=unit.name,
            price_cents=price,
        )
    ]
    # a loan secured on what was sold is repaid first, down to what the units left can carry
    left = loan_base_cents(
        tuple(
            u
            for u in units(state, state.player.id, balances, balance, data)
            if (u.kind, u.id) != (unit.kind, unit.id)
        )
    )
    carried = times(left, balance.scaleview.runway.loan.advance)
    for loan in state.company_loans(state.player.id):
        if loan.instrument != "unit_loan" or not loan.active:
            continue
        due = max(0, loan.balance_cents - carried)
        carried = max(0, carried - loan.balance_cents)
        name = debt.lender_name(loan, data)
        state, _, posted = debt.repay(state, loan, due, f"Repaid from the sale: {name}")
        entries += posted
    return Outcome(state, tuple(entries), tuple(logs))


def apply_units(
    state: GameState,
    action: UnitAction,
    balances: LedgerBalances,
    balance: Balance,
    data: GameData,
) -> Outcome:
    match action:
        case UnitDividend():
            return unit_dividend(state, action, balances, balance, data)
        case SellBankStake():
            return sell_bank_stake(state, action, balances, balance, data)
        case SellUnit():
            return sell_unit(state, action, balances, balance, data)
