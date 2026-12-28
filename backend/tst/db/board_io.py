"""Loading and syncing the board's records (formulas.md 71, M77; migration 0078_m77). Every
collection of `GameState.board_room` lives in `board_record`, one row a record (`kind` = the
BoardState field), its fields in `data`; a changed collection is rewritten whole."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import fields
from typing import Any, Final

from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from tst.db.mna_io import from_data, to_data
from tst.db.models import BoardRecordRow
from tst.sim.finance.board_models import BoardAsk, BoardRequest, BoardState, BoardYear
from tst.sim.state import GameState

COLLECTIONS: Final[dict[str, type]] = {
    "years": BoardYear,
    "requests": BoardRequest,
    "asks": BoardAsk,
}
STRIDE: Final = 1_000_000  # tunable-exempt: row numbers kind_index x STRIDE + position


def load_board(
    session: Session, state: GameState, has_table: Callable[[Session, Any], bool]
) -> GameState:
    """Every board record (0078_m77); a save from before M77 has none."""
    if not has_table(session, BoardRecordRow):
        return state
    found: dict[str, list[Any]] = {k: [] for k in COLLECTIONS}
    for row in session.scalars(select(BoardRecordRow).order_by(BoardRecordRow.n)):
        if row.kind in found:
            found[row.kind].append(from_data(COLLECTIONS[row.kind], row.data))
    if not any(found.values()):
        return state
    return state.evolve(board_room=BoardState(**{k: tuple(v) for k, v in found.items()}))


def sync_board(
    session: Session, old: GameState, new: GameState, has_table: Callable[[Session, Any], bool]
) -> None:
    if not has_table(session, BoardRecordRow) or old.board_room == new.board_room:
        return
    for i, f in enumerate(fields(BoardState)):
        before, after = getattr(old.board_room, f.name), getattr(new.board_room, f.name)
        if before == after:
            continue
        session.execute(delete(BoardRecordRow).where(BoardRecordRow.kind == f.name))
        if after:
            session.execute(
                insert(BoardRecordRow),
                [
                    {"n": i * STRIDE + j, "kind": f.name, "data": to_data(x)}
                    for j, x in enumerate(after)
                ],
            )
