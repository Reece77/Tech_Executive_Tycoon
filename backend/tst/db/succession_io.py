"""Loading and syncing M76's records (formulas.md 70; migration 0077_m76). Every collection of
`GameState.succession` lives in `succession_record`, one row a record (`kind` = the
SuccessionState field), its fields in `data`; a changed collection is rewritten whole (each is
short: areas, and a year of months)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final

from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from tst.db.mna_io import from_data, to_data
from tst.db.models import SuccessionRecordRow
from tst.sim.automation.models import (
    Deputy,
    Notice,
    StaffMonth,
    Stall,
    SuccessionState,
    Vacancy,
)
from tst.sim.state import GameState

COLLECTIONS: Final[dict[str, type]] = {
    "deputies": Deputy,
    "vacancies": Vacancy,
    "stalls": Stall,
    "staff": StaffMonth,
    "notices": Notice,
}
STRIDE: Final = 1_000_000  # tunable-exempt: row numbers kind_index x STRIDE + position


def load_succession(
    session: Session, state: GameState, has_table: Callable[[Session, Any], bool]
) -> GameState:
    """Every succession record (0077_m76); a save from before M76 has none."""
    if not has_table(session, SuccessionRecordRow):
        return state
    found: dict[str, list[Any]] = {k: [] for k in COLLECTIONS}
    for row in session.scalars(select(SuccessionRecordRow).order_by(SuccessionRecordRow.n)):
        if row.kind in found:
            found[row.kind].append(from_data(COLLECTIONS[row.kind], row.data))
    if not any(found.values()):
        return state
    return state.evolve(succession=SuccessionState(**{k: tuple(v) for k, v in found.items()}))


def sync_succession(
    session: Session, old: GameState, new: GameState, has_table: Callable[[Session, Any], bool]
) -> None:
    if not has_table(session, SuccessionRecordRow) or old.succession == new.succession:
        return
    for i, kind in enumerate(COLLECTIONS):
        before, after = getattr(old.succession, kind), getattr(new.succession, kind)
        if before == after:
            continue
        session.execute(delete(SuccessionRecordRow).where(SuccessionRecordRow.kind == kind))
        if after:
            session.execute(
                insert(SuccessionRecordRow),
                [
                    {"n": i * STRIDE + j, "kind": kind, "data": to_data(x)}
                    for j, x in enumerate(after)
                ],
            )
