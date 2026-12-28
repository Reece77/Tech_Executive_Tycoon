"""Warnings to a parent whose cash runs out beside a profitable unit (docs/formulas.md 72.5, M78;
playtest 8: a company went bankrupt while the bank it owned made millions a month).

Phase 7, just before insolvency (14.7): the player's company, with at least one profitable unit
(`units.units`), is warned as its runway falls to each of `runway.months` (6, 3 and 1), one
threshold a month and the longest first. Cash below zero is no months at all, so a company that
falls at once is still warned in each of 14.7's three months."""

from __future__ import annotations

from dataclasses import replace

from simcore.kernel.money import Cents

from tst.sim.data_models import Balance, GameData
from tst.sim.finance.statements import projected_net_burn
from tst.sim.ledger import CASH, LedgerBalances, account_balance
from tst.sim.log import LogItem, inbox_item
from tst.sim.scaleview.models import RunwayWarning
from tst.sim.scaleview.preview import short_money
from tst.sim.scaleview.units import Unit, units
from tst.sim.state import GameState, listed_id

BURN_MONTHS = 3  # tunable-exempt: 72.5: last months whose average burn counts


def group_cash_cents(state: GameState, balances: LedgerBalances) -> Cents:
    """The player's company's cash, with its holding company's, which covers it (28.5)."""
    cid, root = state.player.id, listed_id(state)
    own = account_balance(balances, cid, CASH)
    return own + max(0, account_balance(balances, root, CASH)) if root != cid else own


def months_left(state: GameState, cash: Cents, balance: Balance, data: GameData) -> float | None:
    """Months of cash at the larger of this month's projected net burn and the last three months'
    average; None when it burns nothing. Below zero: no months."""
    cid = state.player.id
    recent = state.company(cid).burn_history[-BURN_MONTHS:]
    average = sum(recent) / len(recent) if recent else 0.0
    burn = max(float(projected_net_burn(state, cid, balance, data)), average)
    if cash < 0:
        return 0.0
    # money-exact: ratio (months of cash)
    return cash / burn if burn > 0 else None


def profitable(found: tuple[Unit, ...]) -> tuple[Unit, ...]:
    return tuple(u for u in found if u.profitable)


def runway_month(
    state: GameState, balances: LedgerBalances, balance: Balance, data: GameData
) -> tuple[GameState, tuple[LogItem, ...]]:
    """Phase 7 (module docstring)."""
    cid = state.player.id
    if not state.company(cid).alive or state.save_meta.game_state != "active":
        return state, ()
    rb = balance.scaleview.runway
    warned = state.scale.warned(cid)
    fs = state.finserv
    if not (warned or fs.banks or fs.insurers or state.ownerships):
        return state, ()  # nothing it owns beside its own business
    cash = group_cash_cents(state, balances)
    left = months_left(state, cash, balance, data)
    if left is None or left > rb.months[0]:
        if warned:  # it has recovered
            others = tuple(w for w in state.scale.warnings if w.company_id != cid)
            state = state.evolve(scale=replace(state.scale, warnings=others))
        return state, ()
    given = {w.months for w in warned}
    due = next((m for m in rb.months if left <= m and m not in given), None)
    if due is None:
        return state, ()
    earning = profitable(units(state, cid, balances, balance, data))
    if not earning:
        return state, ()
    best = max(earning, key=lambda u: (u.profit_cents, -u.id))
    state = state.evolve(
        scale=replace(
            state.scale, warnings=(*state.scale.warnings, RunwayWarning(cid, due, state.turn))
        )
    )
    log = inbox_item(
        state.turn,
        cid,
        "runway_last" if due == rb.months[-1] else "runway_warning",
        link_kind="finance",
        months=due,
        left="no cash left" if left <= 0 else f"about {left:.1f} months of cash",
        unit=best.name,
        # money-exact: ratio (shown: an average month)
        profit=short_money(best.profit_cents / rb.profit_months),
    )
    return state, (log,)
