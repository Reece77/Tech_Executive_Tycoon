"""Stakes the group does not control (docs/formulas.md 31.3): the equity method for 20-50%
and fair value for under 20%, on the owner's own books.

- Each month an associate's carrying amount (1820) moves by the owner's share of the
  company's operating result that month, against 4910.
- Each December a financial investment (1830) is marked to fair value against 4920: the
  stake x the market cap for a listed company, else x the midpoint of its displayed value
  range (28.1; never the hidden value, 31.10)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from fractions import Fraction

from tst.sim.calendar import MONTHS_PER_YEAR
from tst.sim.data_models import Balance, GameData
from tst.sim.group import formulas as gf
from tst.sim.group.models import FULL_STAKE_BP, PersonalStake, Stake
from tst.sim.ledger import (
    ASSOCIATES,
    ASSOCIATES_PROFIT,
    CASH,
    DISPOSAL,
    FAIR_VALUE,
    FINANCIAL_INVESTMENTS,
    LedgerBalances,
    LedgerEntry,
    ledger_line,
)
from tst.sim.log import LogItem, inbox_item
from tst.sim.mna import valuation
from tst.sim.state import GameState, with_public_holding, with_stake

DECEMBER = 11  # tunable-exempt: calendar month index (turn % 12) of December


def account_of(stake: Stake, balance: Balance) -> str:
    return (
        ASSOCIATES if gf.treatment(stake.stake_bp, balance) == "equity" else FINANCIAL_INVESTMENTS
    )


def fair_value_cents(
    state: GameState, stake: Stake, balances: LedgerBalances, balance: Balance, data: GameData
) -> int:
    """The stake's fair value (31.3): its share of the market cap if listed, else of the
    displayed value range's midpoint (28.1)."""
    cid = stake.company_id
    cap = valuation.market_cap_cents(state, cid, balances, balance, data)
    if cap is None:
        low, high = valuation.value_range_cents(state, cid, balances, balance, data)
        cap = (low + high) // 2
    return round(Fraction(stake.stake_bp, FULL_STAKE_BP) * cap)


def stakes_month(
    state: GameState,
    balances: LedgerBalances,
    operating: Mapping[int, int],
    balance: Balance,
    data: GameData,
) -> tuple[GameState, tuple[LedgerEntry, ...]]:
    """Phase 7 (31.3): associates' share of the month's operating result; in December, fair
    value for stakes under 20%. `operating` holds each company's operating result this month."""
    entries: list[LedgerEntry] = []
    december = state.turn % MONTHS_PER_YEAR == DECEMBER
    for stake in [x for x in state.stakes if x.is_open]:
        name = state.company(stake.company_id).name
        if gf.treatment(stake.stake_bp, balance) == "equity":
            share = round(
                Fraction(stake.stake_bp, FULL_STAKE_BP) * operating.get(stake.company_id, 0)
            )
            if share:
                entries.append(
                    LedgerEntry.transfer(
                        turn=state.turn,
                        entity_id=stake.owner_id,
                        memo=f"Share of {name}'s result",
                        debit=ASSOCIATES,
                        credit=ASSOCIATES_PROFIT,
                        amount=share,
                    )
                )
                state = with_stake(
                    state, replace(stake, carrying_cents=stake.carrying_cents + share)
                )
        elif december and state.company(stake.company_id).alive:
            fair = fair_value_cents(state, stake, balances, balance, data)
            moved = fair - stake.carrying_cents
            if moved:
                entries.append(
                    LedgerEntry.transfer(
                        turn=state.turn,
                        entity_id=stake.owner_id,
                        memo=f"Fair value of {name}",
                        debit=FINANCIAL_INVESTMENTS,
                        credit=FAIR_VALUE,
                        amount=moved,
                    )
                )
                state = with_stake(state, replace(stake, carrying_cents=fair))
    return state, tuple(entries)


# --- When the company goes (M67r-A, review 11 #11) -------------------------------------------


def _closed_deals(state: GameState) -> dict[int, int]:
    """Targets whose purchase closed this month (28.3), with the price paid for all of it."""
    return {
        d.target_id: d.price_cents
        for d in state.deals
        if d.status == "closed" and d.resolved_turn == state.turn
    }


def settle_gone(
    state: GameState, balance: Balance
) -> tuple[GameState, tuple[LedgerEntry, ...], tuple[LogItem, ...]]:
    """Phase 7, after closings (M67r-A, review 11 #11): every holding in a company bought this
    month is paid at the deal's price, as an angel stake is (37.2); every holding in a company
    that has failed is written off.

    - A group `Stake`: Dr cash the stake's share of the price, Cr its account (1820/1830) its
      carrying amount, the difference a gain or loss on disposal (4930); on failure, the
      carrying amount to 4930.
    - The founder's `PublicHolding`: their shares x the price per share (the price over the
      company's shares outstanding) to personal cash, against the book cost (9120) with the
      gain or loss; on failure, the cost to losses.
    - The founder's `PersonalStake` (spin-off shares, no book cost): its share of the price
      to personal cash as a gain; on failure it ends with nothing.

    Each entry balances on its own book."""
    from tst.sim.founder.models import GAINS, LOSSES, PERSONAL_CASH, PUBLIC_SHARES
    from tst.sim.founder.wealth import post, shares_outstanding

    sold = _closed_deals(state)
    entries: list[LedgerEntry] = []
    logs: list[LogItem] = []
    from tst.sim.founder.angel import group_ids

    mine = group_ids(state)

    def gone(company_id: int) -> bool:
        return company_id in sold or not state.company(company_id).alive

    for stake in [x for x in state.stakes if x.is_open and gone(x.company_id)]:
        company = state.company(stake.company_id)
        account = account_of(stake, balance)
        paid = stake.company_id in sold
        proceeds = (
            round(Fraction(stake.stake_bp, FULL_STAKE_BP) * sold[stake.company_id]) if paid else 0
        )
        gain = proceeds - stake.carrying_cents
        lines = tuple(
            x
            for x in (
                ledger_line(CASH, proceeds),
                ledger_line(account, -stake.carrying_cents),
                ledger_line(DISPOSAL, -gain),
            )
            if x.amount
        )
        if lines:
            memo = f"{company.name} acquired: stake paid" if paid else f"{company.name} failed"
            entries.append(LedgerEntry(state.turn, stake.owner_id, memo, lines))
        state = with_stake(state, replace(stake, carrying_cents=0, to_turn=state.turn))
        if stake.owner_id in mine:
            logs.append(_log(state, company.id, paid, proceeds if paid else stake.carrying_cents))
    for held in [h for h in state.public_holdings if h.shares > 0 and gone(h.company_id)]:
        company = state.company(held.company_id)
        if company.is_player:
            continue
        paid = held.company_id in sold
        memo = f"{company.name} acquired: shares paid" if paid else f"{company.name} failed"
        proceeds = 0
        if paid:
            outstanding = shares_outstanding(state, held.company_id, balance)
            proceeds = round(Fraction(held.shares * sold[held.company_id], outstanding))
        state = post(
            state, held.person_id, memo, "shares", PERSONAL_CASH, PUBLIC_SHARES, held.cost_cents
        )
        gain = proceeds - held.cost_cents
        if gain > 0:
            state = post(state, held.person_id, memo, "shares", PERSONAL_CASH, GAINS, gain)
        elif gain < 0:
            state = post(state, held.person_id, memo, "shares", LOSSES, PERSONAL_CASH, -gain)
        state = with_public_holding(state, replace(held, shares=0, cost_cents=0))
        logs.append(_log(state, company.id, paid, proceeds if paid else held.cost_cents))
    kept: list[PersonalStake] = []
    for ps in state.personal_stakes:
        if not gone(ps.company_id):
            kept.append(ps)
            continue
        company = state.company(ps.company_id)
        if ps.company_id in sold:
            proceeds = round(Fraction(ps.stake_bp, FULL_STAKE_BP) * sold[ps.company_id])
            memo = f"{company.name} acquired: shares paid"
            state = post(state, ps.person_id, memo, "shares", PERSONAL_CASH, GAINS, proceeds)
            logs.append(_log(state, company.id, True, proceeds))
        else:
            logs.append(_log(state, company.id, False, 0))
    if len(kept) != len(state.personal_stakes):
        state = state.evolve(personal_stakes=tuple(kept))
    return state, tuple(entries), tuple(logs)


def _log(state: GameState, company_id: int, paid: bool, amount: int) -> LogItem:
    return inbox_item(
        state.turn,
        state.player.id,
        "stake_paid" if paid else "stake_written_off",
        link_kind="rival",
        link_id=company_id,
        company=state.company(company_id).name,
        amount_cents=amount,
    )
