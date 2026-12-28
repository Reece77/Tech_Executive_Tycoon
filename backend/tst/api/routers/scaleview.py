"""The scale preview of a capital-heavy order (M78, docs/formulas.md 72.2): read before the first
dollar. It changes nothing, so it is a plain read of the save, POSTed for the order's fields."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from simcore.kernel.money import BP_DENOMINATOR, round_half_even

from tst.api import views
from tst.api.deps import DataDep, SettingsDep
from tst.api.routers.game import _founder_id, _path, _state
from tst.api.routers.saves import ERRORS
from tst.api.schemas.scaleview import (
    BankStakeIn,
    OwnedUnitOut,
    RunwayActionOut,
    RunwayOut,
    ScalePreviewIn,
    ScalePreviewOut,
    SellUnitIn,
    SmallerWayOut,
    UnitDividendIn,
)
from tst.db import inbox, repository
from tst.loader import LoadedData
from tst.sim.actions import Action
from tst.sim.finance import debt
from tst.sim.ledger import LedgerBalances
from tst.sim.scaleview import runway
from tst.sim.scaleview import units as un
from tst.sim.scaleview.orders import Order, scale_preview
from tst.sim.scaleview.preview import ScalePreview
from tst.sim.scaleview.preview import units as unit_words
from tst.sim.state import GameState, company_cash

router = APIRouter(prefix="/api/saves/{save_id}", tags=["scale preview"])


def preview_out(v: ScalePreview) -> ScalePreviewOut:
    return ScalePreviewOut(
        title=v.title,
        verdict=v.verdict,
        text=v.text,
        scale_text=unit_words(v.scale, v.unit) if v.scale is not None else "No scale breaks even",
        limit_text=f"{unit_words(v.limit, v.unit)} ({v.limit_label})"
        if v.limit is not None
        else None,
        expected_text=unit_words(v.expected, v.unit) if v.expected is not None else None,
        months=v.months,
        capex_cents=v.capex_cents,
        losses_cents=v.losses_cents,
        need_cents=v.need_cents,
        cash_cents=v.cash_cents,
        credit_cents=v.credit_cents,
        assumptions=list(v.assumptions),
        smaller=[SmallerWayOut(key=s.key, label=s.label, text=s.text) for s in v.smaller],
    )


@router.post(
    "/scale-preview",
    response_model=ScalePreviewOut,
    responses=ERRORS,
    operation_id="previewScale",
)
def preview_scale(
    save_id: str, body: ScalePreviewIn, settings: SettingsDep, data: DataDep
) -> ScalePreviewOut:
    """The scale, time and cash an order needs, against what the company has."""
    with repository.read_session(_path(settings, save_id)) as session:
        state = repository.read_state(session)
        cash = company_cash(repository.current_balances(session, state.turn), state.player.id)
    fields = body.model_dump()
    fields["regions"] = tuple(fields["regions"])
    order = Order(**fields)
    return preview_out(
        scale_preview(state, state.player.id, order, cash, data.balance, data.game_data)
    )


# --- A parent beside a profitable unit (72.5) --------------------------------------------------


def _unit_out(
    state: GameState, u: un.Unit, balances: LedgerBalances, data: LoadedData
) -> OwnedUnitOut:
    b, gd = data.balance, data.game_data
    pay = un.payable(state, u, balances, b, gd)
    stake_bp, stake_price, stake_problem = 0, 0, None
    if u.kind == "bank":
        bank = state.finserv.bank(u.id)
        assert bank is not None
        stake_bp = un.most_stake_bp(bank, b)
        stake_price = un.stake_price_cents(u, stake_bp, b)
        if stake_bp == 0:
            stake_problem = "you have sold all you can and keep control"
    else:
        stake_problem = (
            "sell it on the Group screen"
            if u.kind == "subsidiary"
            else "an insurer is sold with its line, in a product deal"
        )
    sale = un.sale_price_cents(state, u, b, gd) if u.kind != "insurer" else 0
    return OwnedUnitOut(
        kind=u.kind,
        id=u.id,
        name=u.name,
        profitable=u.profitable,
        month_profit_cents=round_half_even(u.profit_cents, b.scaleview.runway.profit_months),
        public_value_cents=u.value_cents,
        share=u.share_bp / BP_DENOMINATOR,  # money-exact: ratio
        dividend_cents=round_half_even(pay.amount_cents * u.share_bp, BP_DENOMINATOR),
        dividend_paid_cents=pay.amount_cents,
        dividend_approval=pay.approval,
        dividend_problem=pay.problem,
        stake_max=stake_bp / BP_DENOMINATOR,  # money-exact: ratio
        stake_price_cents=stake_price,
        stake_problem=stake_problem,
        sale_cents=sale,
        sale_problem="an insurer is sold with its line, in a product deal"
        if u.kind == "insurer"
        else None,
    )


def _runway(path: Path, data: LoadedData) -> RunwayOut:
    with repository.read_session(path) as session:
        state = repository.read_state(session)
        balances = repository.current_balances(session, state.turn)
    b, gd = data.balance, data.game_data
    cid = state.player.id
    found = un.units(state, cid, balances, b, gd)
    cash = runway.group_cash_cents(state, balances)
    months = runway.months_left(state, cash, b, gd)
    loan = debt.terms(state, cid, "unit_loan", b, gd, un.loan_base_cents(found))
    return RunwayOut(
        cash_cents=cash,
        months=None if months is None else round(months, 1),
        warned_months=sorted((w.months for w in state.scale.warned(cid)), reverse=True),
        units=[_unit_out(state, u, balances, data) for u in found],
        loan_max_cents=loan.max_cents if loan.problem is None else 0,
        loan_problem=loan.problem,
        energy=b.scaleview.runway.energy,
    )


def _act(path: Path, data: LoadedData, action: Action) -> RunwayActionOut:
    state = repository.run_action(path, data, action).new_state
    with repository.open_session(path) as session:
        unread = inbox.unread_count(session, state.player.id)
    return RunwayActionOut(
        runway=_runway(path, data), energy=views.energy(state, data), unread_inbox=unread
    )


@router.get("/runway", response_model=RunwayOut, responses=ERRORS, operation_id="getRunway")
def get_runway(save_id: str, settings: SettingsDep, data: DataDep) -> RunwayOut:
    """The company's runway beside the banks and subsidiaries it owns, and what they can do."""
    return _runway(_path(settings, save_id), data)


@router.post(
    "/runway/dividend",
    response_model=RunwayActionOut,
    responses=ERRORS,
    operation_id="unitDividend",
)
def unit_dividend(
    save_id: str, body: UnitDividendIn, settings: SettingsDep, data: DataDep
) -> RunwayActionOut:
    """A dividend from a bank, insurer or subsidiary, within its regulator's limits."""
    path = _path(settings, save_id)
    actor = _founder_id(_state(path))
    return _act(path, data, un.UnitDividend(actor, body.kind, body.id, body.amount_cents))


@router.post(
    "/runway/bank-stake",
    response_model=RunwayActionOut,
    responses=ERRORS,
    operation_id="sellBankStake",
)
def sell_bank_stake(
    save_id: str, body: BankStakeIn, settings: SettingsDep, data: DataDep
) -> RunwayActionOut:
    """Sell part of a bank to outside holders and keep control."""
    path = _path(settings, save_id)
    actor = _founder_id(_state(path))
    bp = round(body.stake * BP_DENOMINATOR)
    return _act(path, data, un.SellBankStake(actor, body.bank_id, bp))


@router.post(
    "/runway/sell", response_model=RunwayActionOut, responses=ERRORS, operation_id="sellUnit"
)
def sell_unit(
    save_id: str, body: SellUnitIn, settings: SettingsDep, data: DataDep
) -> RunwayActionOut:
    """Sell a bank or a subsidiary outright; a loan secured on it is repaid from the price."""
    path = _path(settings, save_id)
    actor = _founder_id(_state(path))
    return _act(path, data, un.SellUnit(actor, body.kind, body.id))
