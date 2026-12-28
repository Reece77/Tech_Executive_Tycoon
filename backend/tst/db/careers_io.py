"""Loading and syncing M63's records (formulas.md 68; migration 0072_m63). Every collection of
`GameState.careers` lives in `career_record`, one row a record: `kind` the CareersState field,
`key` the record's id and `data` its fields. A sync rewrites only the records that changed, so
a month's reasons for a few people write a few rows."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final

from sqlalchemy import and_, delete, insert, select
from sqlalchemy.orm import Session

from tst.db.mna_io import from_data, to_data
from tst.db.models import CareerRecordRow
from tst.sim.people.careers import (
    ApproachNote,
    CareerRecord,
    CareersState,
    ContractClauses,
    MentorPair,
    ReasonEntry,
    ReasonLog,
)
from tst.sim.state import GameState

KEYS: Final[dict[str, str]] = {
    "records": "person_id",
    "reasons": "person_id",
    "mentors": "mentee_id",
    "notes": "approach_id",
    "clauses": "person_id",  # M77 (71.4)
}
TYPES: Final[dict[str, type]] = {
    "records": CareerRecord,
    "mentors": MentorPair,
    "notes": ApproachNote,
    "clauses": ContractClauses,
}


def _encode(kind: str, x: Any) -> dict[str, Any]:
    if isinstance(x, ReasonLog):
        return {"entries": [[e.turn, e.key, e.points] for e in x.entries]}
    return to_data(x, skip=(KEYS[kind],))


def _decode(kind: str, key: int, data: dict[str, Any]) -> Any:
    if kind == "reasons":
        entries = tuple(
            ReasonEntry(int(t), str(k), float(p)) for t, k, p in data.get("entries", [])
        )
        return ReasonLog(key, entries)
    return from_data(TYPES[kind], data, **{KEYS[kind]: key})


def load_careers(
    session: Session, state: GameState, has_table: Callable[[Session, Any], bool]
) -> GameState:
    """Every people-depth record (0072_m63); a save from before M63 has none."""
    if not has_table(session, CareerRecordRow):
        return state
    found: dict[str, list[Any]] = {k: [] for k in KEYS}
    rows = session.scalars(
        select(CareerRecordRow).order_by(CareerRecordRow.kind, CareerRecordRow.key)
    )
    for row in rows:
        if row.kind in found:
            found[row.kind].append(_decode(row.kind, row.key, row.data))
    return state.evolve(careers=CareersState(**{k: tuple(v) for k, v in found.items()}))


def sync_careers(
    session: Session, old: GameState, new: GameState, has_table: Callable[[Session, Any], bool]
) -> None:
    if not has_table(session, CareerRecordRow) or old.careers is new.careers:
        return
    for kind, attr in KEYS.items():
        before, after = getattr(old.careers, kind), getattr(new.careers, kind)
        if before is after or before == after:
            continue
        was = {getattr(x, attr): x for x in before}
        now = {getattr(x, attr): x for x in after}
        gone = [k for k, x in was.items() if now.get(k) != x]
        if gone:
            session.execute(
                delete(CareerRecordRow).where(
                    and_(CareerRecordRow.kind == kind, CareerRecordRow.key.in_(gone))
                )
            )
        fresh = [
            {"kind": kind, "key": k, "data": _encode(kind, x)}
            for k, x in now.items()
            if was.get(k) != x
        ]
        if fresh:
            session.execute(insert(CareerRecordRow), fresh)
