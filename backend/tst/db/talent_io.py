"""Loading and syncing M70's records (formulas.md 69; migration 0075_m70). Every collection of
`GameState.talent` lives in `talent_record`, one row a record (`kind` = the TalentState field),
its fields in `data`; a changed collection is rewritten whole. A report's ranges are stored as
`[key, hw, offset, last_updated_turn]` lists."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import fields
from typing import Any, Final

from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from tst.db.mna_io import from_data, to_data
from tst.db.models import TalentRecordRow
from tst.sim.people.models import RevealRecord
from tst.sim.state import GameState
from tst.sim.talent.models import (
    Assignment,
    Course,
    Goodwill,
    Graduate,
    Intern,
    Partnership,
    Place,
    PoolEntry,
    Report,
    Reputation,
    RivalShortlist,
    TalentState,
    TrainingBudget,
)

COLLECTIONS: Final[dict[str, type]] = {
    "assignments": Assignment,
    "pool": PoolEntry,
    "reports": Report,
    "partnerships": Partnership,
    "goodwill": Goodwill,
    "interns": Intern,
    "places": Place,
    "graduates": Graduate,
    "reputation": Reputation,
    "courses": Course,
    "budgets": TrainingBudget,
    "shortlists": RivalShortlist,
}
STRIDE: Final = 1_000_000  # tunable-exempt: row numbers kind_index x STRIDE + position
PEOPLE_KINDS: Final = ("pool", "interns", "places", "graduates")


def _dump(record: Any) -> dict[str, Any]:
    if isinstance(record, Report):
        data = to_data(record, skip=("attributes",))
        data["attributes"] = [
            [k, r.hw, r.offset, r.last_updated_turn] for k, r in record.attributes
        ]
        return data
    return to_data(record)


def _load(kind: str, data: dict[str, Any]) -> Any:
    if kind == "reports":
        attrs = tuple((k, RevealRecord(hw, off, t)) for k, hw, off, t in data["attributes"])
        rest = {k: v for k, v in data.items() if k != "attributes"}
        return from_data(Report, rest, attributes=attrs)
    return from_data(COLLECTIONS[kind], data)


def talent_people(session: Session, has_table: Callable[[Session, Any], bool]) -> set[int]:
    """Person ids the pipeline needs loaded (TalentState.people, read from the rows)."""
    if not has_table(session, TalentRecordRow):
        return set()
    ids: set[int] = set()
    rows = session.scalars(select(TalentRecordRow).where(TalentRecordRow.kind.in_(PEOPLE_KINDS)))
    for row in rows:
        if row.kind == "places" and row.data.get("status") == "declined":
            continue
        ids.add(int(row.data["person_id"]))
    return ids


def load_talent(
    session: Session, state: GameState, has_table: Callable[[Session, Any], bool]
) -> GameState:
    """Every talent record (0075_m70); a save from before M70 has none."""
    if not has_table(session, TalentRecordRow):
        return state
    found: dict[str, list[Any]] = {k: [] for k in COLLECTIONS}
    for row in session.scalars(select(TalentRecordRow).order_by(TalentRecordRow.n)):
        if row.kind in found:
            found[row.kind].append(_load(row.kind, row.data))
    if not any(found.values()):
        return state
    return state.evolve(talent=TalentState(**{k: tuple(v) for k, v in found.items()}))


def sync_talent(
    session: Session, old: GameState, new: GameState, has_table: Callable[[Session, Any], bool]
) -> None:
    if not has_table(session, TalentRecordRow) or old.talent == new.talent:
        return
    for i, f in enumerate(fields(TalentState)):
        before, after = getattr(old.talent, f.name), getattr(new.talent, f.name)
        if before == after:
            continue
        session.execute(delete(TalentRecordRow).where(TalentRecordRow.kind == f.name))
        if after:
            session.execute(
                insert(TalentRecordRow),
                [
                    {"n": i * STRIDE + j, "kind": f.name, "data": _dump(x)}
                    for j, x in enumerate(after)
                ],
            )
