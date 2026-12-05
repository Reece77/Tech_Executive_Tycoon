"""Rival Intelligence (M62, docs/formulas.md 67.6). Read-only."""

from __future__ import annotations

from fastapi import APIRouter

from tst.api.deps import DataDep, SettingsDep
from tst.api.intelligence_views import intelligence_out
from tst.api.routers.game import _path
from tst.api.routers.saves import ERRORS
from tst.api.schemas.intelligence import IntelligenceOut
from tst.db import repository

router = APIRouter(prefix="/api/saves/{save_id}", tags=["rivals"])


@router.get(
    "/intelligence",
    response_model=IntelligenceOut,
    responses=ERRORS,
    operation_id="getRivalIntelligence",
)
def rival_intelligence(save_id: str, settings: SettingsDep, data: DataDep) -> IntelligenceOut:
    """Each strategic rival: observed moves, statements, the stance and your analysts' guess."""
    with repository.read_session(_path(settings, save_id)) as session:
        state = repository.read_state(session)
    return intelligence_out(state, data)
