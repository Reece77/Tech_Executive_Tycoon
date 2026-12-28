"""M78 (formulas.md 72.5): a parent short of cash beside a profitable bank or subsidiary is warned
at 6, 3 and 1 months of runway, and can bring up a dividend, sell a stake, borrow against it or
sell it, inside the bank's capital rules (64.1)."""

from __future__ import annotations

from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import tst.sim.actions  # noqa: F401
from tests.helpers import fresh_game
from tests.unit.test_m16_group_membership import _assert_balanced, _two_brands
from tests.unit.test_m54_banks import banking_line, chartered
from tst.loader import LoadedData
from tst.sim.actions.finance import TakeLoan, apply_finance
from tst.sim.alerts import alerts
from tst.sim.calendar import ym_to_turn
from tst.sim.errors import FinanceRuleError, ScaleRuleError
from tst.sim.finance import debt, insolvency
from tst.sim.finance.statements import projected_net_burn
from tst.sim.finserv import banks
from tst.sim.finserv.models import Bank, BankMonth
from tst.sim.ledger import CASH, DEBT, USD, LedgerEntry
from tst.sim.log import LogItem
from tst.sim.scaleview import runway
from tst.sim.scaleview.units import (
    SellBankStake,
    SellUnit,
    UnitDividend,
    apply_units,
    bank_payable,
    bank_value_cents,
    loan_base_cents,
    sale_price_cents,
    units,
)
from tst.sim.state import GameState, owner_at

PLAYER = 1
M = 100_000_000  # a million dollars, in cents
PROFIT = 3 * M


def _parent(
    loaded: LoadedData, equity: int = 300 * M, loans: int = 1_000 * M, profit: int = PROFIT
) -> GameState:
    """Playtest 8's parent: a chartered bank with a year of $3M months."""
    start = ym_to_turn(2019, 6)
    state = banking_line(replace(fresh_game(loaded), turn=start), 100_000.0, 5_000.0)
    kind = loaded.game_data.finserv.banking.loan_kinds[0].key  # type: ignore[union-attr]
    deposits = 1_500 * M
    state = chartered(
        state,
        charter_turn=start - 24,
        consumer_deposits_cents=deposits,
        loans=((kind, loans),),
        reserves_cents=deposits + equity - loans,
        capital_in_cents=equity,
    )
    months = tuple(
        BankMonth(
            turn=start - 12 + k,
            bank_id=1,
            deposits_cents=deposits,
            loans_cents=loans,
            securities_cents=0,
            securities_value_cents=0,
            reserves_cents=deposits + equity - loans,
            cet1_cents=equity - (11 - k) * profit,
            rwa_cents=loans,
            interest_income_cents=profit,
            deposit_interest_cents=0,
            charge_offs_cents=0,
            policy_rate=2.0,
            deposit_rate=1.0,
            uninsured_share=0.1,
            requirement=0.07,
        )
        for k in range(12)
    )
    return state.evolve(finserv=replace(state.finserv, bank_months=months))


def _books(cash: int) -> dict[tuple[int, str, str], int]:
    return {(PLAYER, CASH, USD): cash}


def _founder(state: GameState) -> int:
    who = state.founder_of(PLAYER)
    assert who is not None
    return who.id


def _balanced(entries: tuple[LedgerEntry, ...]) -> bool:
    return all(sum(x.amount for x in e.lines) == 0 for e in entries)


def _bank(state: GameState) -> Bank:
    bank = state.finserv.bank(1)
    assert bank is not None
    return bank


def every_letter(loaded: LoadedData) -> list[LogItem]:
    """The inbox's lines of 72.5: the warnings, a dividend, a stake and the sale."""
    b, d = loaded.balance, loaded.game_data
    state = _parent(loaded)
    who, said = _founder(state), []
    for _ in range(3):
        state, logs = runway.runway_month(state, _books(-50 * M), b, d)
        said += list(logs)
        state = replace(state, turn=state.turn + 1)
    state = _parent(loaded)
    for act in (
        UnitDividend(who, "bank", 1, 10 * M),
        SellBankStake(who, 1, 2_000),
        SellUnit(who, "bank", 1),
    ):
        out = apply_units(state, act, _books(0), b, d)
        state, said = out.state, [*said, *out.log]
    return said


def test_playtest_8s_parent_is_warned_at_six_three_and_one_months(loaded: LoadedData) -> None:
    b, d = loaded.balance, loaded.game_data
    state = _parent(loaded)
    burn = projected_net_burn(state, PLAYER, b, d)
    assert burn > 0
    told = []
    for months in (8.0, 5.5, 4.5, 2.9, 2.0, 0.9, 0.4):
        state, logs = runway.runway_month(state, _books(round(months * burn)), b, d)
        told.append([(x.template, dict(x.params)["months"]) for x in logs])
        state = replace(state, turn=state.turn + 1)
        rows = state.finserv.bank_months
        state = state.evolve(
            finserv=replace(
                state.finserv, bank_months=(*rows, replace(rows[-1], turn=state.turn - 1))
            )
        )
    assert told == [
        [],
        [("runway_warning", 6)],
        [],
        [("runway_warning", 3)],
        [],
        [("runway_last", 1)],
        [],
    ]
    standing = {a.key for a in alerts(state, 0, b, d)}
    assert {"runway:6", "runway:3", "runway:1"} <= standing  # Until needed and Holiday stop
    state, logs = runway.runway_month(state, _books(round(20 * burn)), b, d)
    assert not logs and not state.scale.warned(PLAYER)  # recovered


def test_a_parent_that_falls_at_once_still_gets_three_warnings(loaded: LoadedData) -> None:
    b, d = loaded.balance, loaded.game_data
    state = _parent(loaded)
    given_at = []
    for _ in range(3):
        books = _books(-50 * M)
        state, logs = runway.runway_month(state, books, b, d)
        given_at += [dict(x.params)["months"] for x in logs]
        assert state.save_meta.game_state == "active"
        state, _ = insolvency.insolvency(state, books, b, d)
        state = replace(state, turn=state.turn + 1)
    assert given_at == [6, 3, 1]
    assert state.save_meta.game_state == "bankrupt"


def test_no_warning_without_a_profitable_unit(loaded: LoadedData) -> None:
    b, d = loaded.balance, loaded.game_data
    alone = replace(fresh_game(loaded), turn=ym_to_turn(2019, 6))
    losing = _parent(loaded, profit=-M)
    for state in (alone, losing):
        after, logs = runway.runway_month(state, _books(-M), b, d)
        assert not logs and after == state


def test_capital_above_the_requirement_comes_up_freely(loaded: LoadedData) -> None:
    b, d = loaded.balance, loaded.game_data
    state = _parent(loaded)
    bank = _bank(state)
    most = bank_payable(state, bank, b, d)
    need = banks.requirement(bank, state.turn, d, b)
    assert most.approval is None and most.problem is None
    assert most.amount_cents == bank.equity_cents - round(banks.rwa_cents(bank, d) * need)
    act = UnitDividend(_founder(state), "bank", 1, most.amount_cents)
    out = apply_units(state, act, _books(0), b, d)
    after = _bank(out.state)
    assert after.equity_cents == bank.equity_cents - most.amount_cents
    assert banks.ratio(after, d) >= need - 1e-9
    assert _balanced(out.entries)
    assert [x.amount for x in out.entries[0].lines if x.account == CASH] == [most.amount_cents]
    with pytest.raises(ScaleRuleError):
        more = UnitDividend(_founder(state), "bank", 1, most.amount_cents + 1)
        apply_units(state, more, _books(0), b, d)


def test_inside_the_buffer_the_regulator_allows_a_falling_share(loaded: LoadedData) -> None:
    b, d = loaded.balance, loaded.game_data
    small = 3 * M // 10  # so the minimum does not bind first
    base = _parent(loaded, loans=1_400 * M, profit=small)
    bank = _bank(base)
    rwa = banks.rwa_cents(bank, d)
    low = banks.minimum(base.turn, d)
    need = banks.requirement(bank, base.turn, d, b)
    allowed = []
    for left in (0.9, 0.6, 0.3, 0.1, -0.1):
        equity = round(rwa * (low + left * (need - low)))
        state = _parent(loaded, equity=equity, loans=1_400 * M, profit=small)
        most = bank_payable(state, _bank(state), b, d)
        allowed.append(most.amount_cents)
        if most.amount_cents:
            assert most.approval is not None and "approves" in most.approval
            assert equity - most.amount_cents >= round(rwa * low) - 1
        else:
            assert most.problem is not None
    year = 12 * small
    assert allowed[0] == round(0.6 * year) and allowed[1] == round(0.4 * year)
    assert allowed[2] == round(0.2 * year) and allowed[3] == allowed[4] == 0


def test_what_was_already_paid_counts_against_the_year(loaded: LoadedData) -> None:
    b, d = loaded.balance, loaded.game_data
    state = _parent(loaded, loans=1_400 * M)
    bank = _bank(state)
    low, need = banks.minimum(state.turn, d), banks.requirement(bank, state.turn, d, b)
    rwa = banks.rwa_cents(bank, d)
    state = _parent(loaded, equity=round(rwa * (low + 0.9 * (need - low))), loans=1_400 * M)
    most = bank_payable(state, _bank(state), b, d).amount_cents
    half = UnitDividend(_founder(state), "bank", 1, most // 2)
    state = apply_units(state, half, _books(0), b, d).state
    left = bank_payable(state, _bank(state), b, d).amount_cents
    assert left <= most - most // 2


def test_a_frozen_bank_pays_nothing(loaded: LoadedData) -> None:
    b, d = loaded.balance, loaded.game_data
    state = _parent(loaded)
    frozen = replace(_bank(state), frozen_until=state.turn + 3)
    most = bank_payable(state, frozen, b, d)
    assert most.amount_cents == 0 and "frozen" in (most.problem or "")


def test_a_stake_keeps_control_and_shares_the_dividends(loaded: LoadedData) -> None:
    b, d = loaded.balance, loaded.game_data
    state = _parent(loaded)
    who = _founder(state)
    (unit,) = units(state, PLAYER, {}, b, d)
    out = apply_units(state, SellBankStake(who, 1, 4_000), _books(0), b, d)
    assert _balanced(out.entries)
    paid = next(x.amount for x in out.entries[0].lines if x.account == CASH)
    assert paid == round(unit.value_cents * 0.4 * 0.8)
    with pytest.raises(ScaleRuleError):  # 49% at most
        apply_units(out.state, SellBankStake(who, 1, 1_000), _books(0), b, d)
    (after,) = units(out.state, PLAYER, {}, b, d)
    assert after.share_bp == 6_000
    up = apply_units(out.state, UnitDividend(who, "bank", 1, 10 * M), _books(0), b, d)
    assert _balanced(up.entries)
    assert next(x.amount for x in up.entries[0].lines if x.account == CASH) == 6 * M


def test_a_loan_against_the_bank_and_its_covenant(loaded: LoadedData) -> None:
    b, d = loaded.balance, loaded.game_data
    state = _parent(loaded)
    books = _books(0)
    worth = loan_base_cents(units(state, PLAYER, books, b, d))
    t = debt.terms(state, PLAYER, "unit_loan", b, d, worth)
    assert t.problem is None and t.max_cents == round(worth * 0.4)
    assert t.lender is not None and t.interest_only_months == 12
    act = TakeLoan(_founder(state), "unit_loan", t.max_cents)
    out = apply_finance(state, act, b, d, books)
    (loan,) = out.state.company_loans(PLAYER)
    assert loan.instrument == "unit_loan" and _balanced(out.entries)
    (covenant,) = debt.covenants(out.state, loan, 0, b, worth)
    assert covenant.holds
    (broken,) = debt.covenants(out.state, loan, 0, b, worth // 2)
    assert not broken.holds
    with pytest.raises(FinanceRuleError):  # nothing to borrow against
        apply_finance(fresh_game(loaded), act, b, d, books)
    _, _, logs = debt.debt_month(out.state, books, b, d)
    assert not [x for x in logs if x.template == "covenant_breached"]


def test_selling_the_bank_takes_its_books_and_repays_its_loan(loaded: LoadedData) -> None:
    b, d = loaded.balance, loaded.game_data
    state = _parent(loaded)
    who, books = _founder(state), _books(0)
    (unit,) = units(state, PLAYER, books, b, d)
    price = sale_price_cents(state, unit, b, d)
    assert price == unit.value_cents
    state = apply_finance(state, TakeLoan(who, "unit_loan", 50 * M), b, d, books).state
    out = apply_units(state, SellUnit(who, "bank", 1), books, b, d)
    assert _balanced(out.entries)
    bank = _bank(out.state)
    assert bank.status == "sold" and bank.assets_cents == bank.deposits_cents == 0
    assert not units(out.state, PLAYER, books, b, d)
    assert all(s.customers == 0 for s in out.state.segments_of(9101))
    cash = sum(x.amount for e in out.entries for x in e.lines if x.account == CASH)
    assert cash == price - 50 * M
    assert sum(x.amount for e in out.entries for x in e.lines if x.account == DEBT) == 50 * M


def test_a_subsidiary_pays_and_can_be_sold(loaded: LoadedData) -> None:
    game, a, other = _two_brands(loaded)
    b, d = loaded.balance, loaded.game_data
    found = {u.id: u for u in units(game.state, PLAYER, game.balances, b, d)}
    assert {a, other} <= set(found) and all(u.kind == "subsidiary" for u in found.values())
    price = sale_price_cents(game.state, found[a], b, d)
    cash = game.balances[(PLAYER, CASH, USD)]
    game.act(SellUnit(1, "subsidiary", a))
    assert game.balances[(PLAYER, CASH, USD)] == cash + price
    assert owner_at(game.state, a) is None and game.state.company(a).alive
    assert a not in {u.id for u in units(game.state, PLAYER, game.balances, b, d)}
    game.turn()
    _assert_balanced(game, 1)


def test_only_the_founder_decides(loaded: LoadedData) -> None:
    b, d = loaded.balance, loaded.game_data
    state = _parent(loaded)
    with pytest.raises(ScaleRuleError):
        apply_units(state, SellUnit(10**6, "bank", 1), _books(0), b, d)


@settings(max_examples=40, deadline=None)
@given(
    equity=st.integers(min_value=101 * M, max_value=400 * M),
    loans=st.integers(min_value=100 * M, max_value=1_500 * M),
    profit=st.integers(min_value=-M, max_value=5 * M),
)
def test_no_dividend_breaks_the_banks_rules(
    loaded: LoadedData, equity: int, loans: int, profit: int
) -> None:
    b, d = loaded.balance, loaded.game_data
    state = _parent(loaded, equity=equity, loans=loans, profit=profit)
    bank = _bank(state)
    most = bank_payable(state, bank, b, d)
    assert (most.amount_cents > 0) != (most.problem is not None)
    if most.amount_cents <= 0:
        return
    out = apply_units(
        state, UnitDividend(_founder(state), "bank", 1, most.amount_cents), _books(0), b, d
    )
    after = _bank(out.state)
    assert after.reserves_cents >= 0 and _balanced(out.entries)
    assert after.equity_cents >= b.finserv.bank.charter_capital_cents
    assert after.equity_cents >= banks.rwa_cents(after, d) * banks.minimum(state.turn, d) - 1


@given(st.integers(-(10**12), 10**12), st.integers(-(10**12), 10**13))
def test_a_banks_value_stays_between_its_floor_and_cap(
    loaded: LoadedData, profit: int, equity: int
) -> None:
    value = bank_value_cents(profit, equity, loaded.balance)
    held = max(0, equity)
    assert round(0.6 * held) - 1 <= value <= 2 * held + 1
