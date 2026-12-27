"""The scale preview of a capital-heavy order (M78, docs/formulas.md 72.2): read before the first
dollar. It changes nothing, so it is a plain read of the save, POSTed for the order's fields."""

from __future__ import annotations

from fastapi import APIRouter

from tst.api.deps import DataDep, SettingsDep
from tst.api.routers.game import _path
from tst.api.routers.saves import ERRORS
from tst.api.schemas.scaleview import ScalePreviewIn, ScalePreviewOut, SmallerWayOut
from tst.db import repository
from tst.sim.scaleview.orders import Order, scale_preview
from tst.sim.scaleview.preview import ScalePreview, units
from tst.sim.state import company_cash

router = APIRouter(prefix="/api/saves/{save_id}", tags=["scale preview"])


def preview_out(v: ScalePreview) -> ScalePreviewOut:
    return ScalePreviewOut(
        title=v.title,
        verdict=v.verdict,
        text=v.text,
        scale_text=units(v.scale, v.unit) if v.scale is not None else "No scale breaks even",
        limit_text=f"{units(v.limit, v.unit)} ({v.limit_label})" if v.limit is not None else None,
        expected_text=units(v.expected, v.unit) if v.expected is not None else None,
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
