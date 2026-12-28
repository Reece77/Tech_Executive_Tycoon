"""Loading and syncing M78's records (formulas.md 72; migration 0078_m78). Every collection of
`GameState.scale` lives in `scale_record`, one row a record (`kind` = the ScaleState field), its
fields in `data`; a changed collection is rewritten whole."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final

from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from tst.db.mna_io import from_data, to_data
from tst.db.models import ScaleRecordRow
from tst.sim.scaleview.models import Mvno, RunwayWarning, ScaleState
from tst.sim.state import GameState

COLLECTIONS: Final[dict[str, type]] = {"mvnos": Mvno, "warnings": RunwayWarning}
STRIDE: Final = 1_000_000  # tunable-exempt: row numbers kind_index x STRIDE + position


def load_scale(
    session: Session, state: GameState, has_table: Callable[[Session, Any], bool]
) -> GameState:
    """Every M78 record (0078_m78); a save from before M78 has none."""
    if not has_table(session, ScaleRecordRow):
        return state
    found: dict[str, list[Any]] = {k: [] for k in COLLECTIONS}
    for row in session.scalars(select(ScaleRecordRow).order_by(ScaleRecordRow.n)):
        if row.kind in found:
            found[row.kind].append(from_data(COLLECTIONS[row.kind], row.data))
    if not any(found.values()):
        return state
    return state.evolve(scale=ScaleState(**{k: tuple(v) for k, v in found.items()}))


def sync_scale(
    session: Session, old: GameState, new: GameState, has_table: Callable[[Session, Any], bool]
) -> None:
    if not has_table(session, ScaleRecordRow) or old.scale == new.scale:
        return
    for i, kind in enumerate(COLLECTIONS):
        before, after = getattr(old.scale, kind), getattr(new.scale, kind)
        if before == after:
            continue
        session.execute(delete(ScaleRecordRow).where(ScaleRecordRow.kind == kind))
        if after:
            session.execute(
                insert(ScaleRecordRow),
                [
                    {"n": i * STRIDE + j, "kind": kind, "data": to_data(x)}
                    for j, x in enumerate(after)
                ],
            )
