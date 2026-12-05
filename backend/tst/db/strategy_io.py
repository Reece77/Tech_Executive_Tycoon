"""Loading and syncing M62's records (formulas.md 67; migration 0073_m62). Every collection of
`GameState.rival_strategy` lives in `strategy_record`, one row a record (`kind` = the
StrategyState field), its fields in `data`; a changed collection is rewritten whole."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import fields
from typing import Any, Final

from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from tst.db.mna_io import from_data, to_data
from tst.db.models import StrategyRecordRow
from tst.sim.rivals.strategy.models import (
    CopyLaunch,
    PriceWar,
    Relation,
    RelationEvent,
    RivalStrategy,
    StrategyState,
)
from tst.sim.state import GameState

COLLECTIONS: Final[dict[str, type]] = {
    "strategies": RivalStrategy,
    "relations": Relation,
    "events": RelationEvent,
    "wars": PriceWar,
    "copies": CopyLaunch,
}
STRIDE: Final = 1_000_000  # tunable-exempt: row numbers kind_index x STRIDE + position


def load_strategy(
    session: Session, state: GameState, has_table: Callable[[Session, Any], bool]
) -> GameState:
    """Every strategy record (0073_m62); a save from before M62 has none: every rival holds
    its 2010 strategy and no relations."""
    if not has_table(session, StrategyRecordRow):
        return state
    found: dict[str, list[Any]] = {k: [] for k in COLLECTIONS}
    for row in session.scalars(select(StrategyRecordRow).order_by(StrategyRecordRow.n)):
        if row.kind in found:
            found[row.kind].append(from_data(COLLECTIONS[row.kind], row.data))
    return state.evolve(rival_strategy=StrategyState(**{k: tuple(v) for k, v in found.items()}))


def sync_strategy(
    session: Session, old: GameState, new: GameState, has_table: Callable[[Session, Any], bool]
) -> None:
    if not has_table(session, StrategyRecordRow) or old.rival_strategy == new.rival_strategy:
        return
    for i, f in enumerate(fields(StrategyState)):
        before, after = getattr(old.rival_strategy, f.name), getattr(new.rival_strategy, f.name)
        if before == after:
            continue
        session.execute(delete(StrategyRecordRow).where(StrategyRecordRow.kind == f.name))
        if after:
            session.execute(
                insert(StrategyRecordRow),
                [
                    {"n": i * STRIDE + j, "kind": f.name, "data": to_data(x)}
                    for j, x in enumerate(after)
                ],
            )
