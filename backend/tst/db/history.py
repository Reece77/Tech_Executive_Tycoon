"""Old history rows summarised, not lost (M30 sub-task 4; data-dictionary.md).

A save gains a month-end snapshot per company, log items and World news every month. Past a
retention window (balance.yaml `retention`) they are thinned, at the month's commit (ADR-0004:
in the turn's transaction), for the months that just left the window:

- **Snapshots** older than `snapshot_months` keep the quarter's last month (March, June,
  September, December), every month of the company's first year (an achievement reads it),
  and every month that set a new high of a value the Hall of Fame shows (`PEAK_KEYS`): the
  earliest month of each peak is such a record, so the peaks are exactly what they were.
- **Log items** (`turn_log`) older than `log_months` become a count a company, kind and year
  (`turn_log_summary`), a year at a time once all its months are past the window.
- **World news** leaves the state after `world.news_months` (the engine's window, unchanged);
  the items of the `major_news` kinds go to `world_news_archive` as they leave, and the World
  news screen shows them after the state's.
- **Candidates' records** (M45, for 60-year dynasty saves): each June, a person who was
  only ever a candidate, whose candidacy closed more than `candidate_people_months` ago, who
  is not in the state and whom no other row names, keeps their `person` row (the Timeline
  names them) but loses the rows nothing reads once they are gone: skills, personality,
  hidden traits, interests, tags, city, records of what an observer knew, their state and
  relocation (`CANDIDATE_RECORDS`). The engine loads people in the state only.

The engine never reads these rows back (the turn reads the last month's snapshot at most), so
results are unchanged. `save_meta.history_pruned_through` is the last month already thinned.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import asdict
from typing import Final

from sqlalchemy import Table, delete, func, insert, select, text
from sqlalchemy.orm import Session

from tst.db.models import (
    Base,
    CompanyRow,
    SaveMetaRow,
    TurnLogRow,
    TurnLogSummaryRow,
    TurnSnapshotRow,
    WorldNewsArchiveRow,
)
from tst.sim.calendar import HISTORY_START_TURN, MONTHS_PER_YEAR
from tst.sim.data_models import RetentionBalance
from tst.sim.world.models import WorldNews

# M45: a closed candidate's rows that only describe them (nothing reads them once they have
# left the state); the person row stays, and so do their candidate and offer rows
CANDIDATE_RECORDS: Final = (
    "person_skill",
    "person_personality",
    "person_hidden",
    "person_interest",
    "person_tag",
    "person_tag_reveal",
    "person_reveal",
    "person_profile_reveal",
    "person_state",
    "person_city",
    "candidate_relocation",
)
# at most this many people a June, the longest-closed first: an older save's backlog of
# decades is worked off over the years, not in one month (M45: 42,000 people took 2.6 s;
# M62's timing fix halved M45's 3,000: a 2100 save's June took 300 ms more than its May)
PRUNE_BATCH: Final = 1500  # tunable-exempt: a bound on one month's work, not a game rule
PRUNE_CHUNK: Final = 4000  # tunable-exempt: backlog rows read at a time (filters drop few)
# references to a person that a closed candidate has as a candidate (kept with them)
CANDIDATE_OWN: Final = frozenset({("candidate", "person_id"), ("offer", "candidate_id")})
# June, half a year from the periodic backup that follows each December's commit: on a slow
# disk the year's deletes and the backup's copy of the save, together, made one month 2x slow
PRUNE_MONTH: Final = 5  # tunable-exempt: month index in the year (0 = January); not a game rule
PEAK_KEYS: Final = ("arr_cents", "headcount")  # the Hall of Fame's peaks (history_views)
QUARTER_END: Final = 2  # tunable-exempt: month index within a quarter that is kept (Mar, Jun..)
FIRST_YEAR: Final = 12  # tunable-exempt: months of a company's first year, all kept


Peaks = dict[tuple[int, str], float]  # (company, key) -> the highest value so far

# M30: per save, (its seed, the last month thinned, the peaks of every month up to it): the
# peaks only grow, so the next month's prune carries them on instead of scanning the history.
_PEAKS: dict[str, tuple[int, int, Peaks]] = {}


def prune(session: Session, played: int, keep: RetentionBalance) -> None:
    """Thin the months that have left the windows by the month `played` (module docstring),
    from the month after `save_meta.history_pruned_through`."""
    meta = session.scalars(select(SaveMetaRow)).one()
    # M50: a 2008 game's months from -24; a 2010 or later start's from 0, as before
    first = min(meta.created_turn, 0)
    done = first - 1 if meta.history_pruned_through is None else meta.history_pruned_through
    last = played - max(keep.snapshot_months, keep.log_months)
    if last <= done:
        return
    session.flush()
    founded = {i: t for i, t in session.execute(select(CompanyRow.id, CompanyRow.founded_turn))}
    where = str(session.connection().engine.url.database)
    kept = _PEAKS.get(where)
    if kept is not None and kept[:2] == (meta.master_seed, done):
        peaks = dict(kept[2])
    else:
        peaks = _peaks_through(session, done)
    for month in range(done + 1, last + 1):
        _thin_snapshots(session, month, founded, peaks)
        if month % MONTHS_PER_YEAR == MONTHS_PER_YEAR - 1:
            _summarise_log_year(session, month // MONTHS_PER_YEAR)
    meta.history_pruned_through = last
    _PEAKS[where] = (meta.master_seed, last, peaks)  # a rolled-back turn leaves `done` behind


# June's chunk of closed candidates, in (closed, id) order after the last one read; served by
# `ix_candidate_closed` with no scan or temporary sort (M67r-A, review 11 #28)
CANDIDATE_CHUNK = (
    "SELECT c.person_id, COALESCE(c.resolved_turn, c.expires_turn) AS closed "
    "FROM candidate c JOIN person p ON p.id = c.person_id "
    "WHERE c.status != 'open' AND COALESCE(c.resolved_turn, c.expires_turn) <= :cutoff "
    "AND (COALESCE(c.resolved_turn, c.expires_turn), c.person_id) > (:closed, :id) "
    "AND NOT p.is_founder "
    "AND EXISTS (SELECT 1 FROM person_skill s WHERE s.person_id = c.person_id) "
    "ORDER BY closed, c.person_id LIMIT :chunk"
)


def _leading_columns(session: Session, table: str) -> set[str]:
    """The columns some index of `table` leads with (its integer primary key included)."""
    out = {
        str(r[2])
        for (name,) in [(i[1],) for i in session.execute(text(f'PRAGMA index_list("{table}")'))]
        for r in session.execute(text(f'PRAGMA index_info("{name}")'))
        if r[0] == 0
    }
    out |= {str(c[1]) for c in session.execute(text(f'PRAGMA table_info("{table}")')) if c[5] == 1}
    return out


def _named_filter(table: str, column: str, indexed: bool) -> str:
    """June's filter of the people `table` names in `column`. M60c: where an index leads with
    the column, each person is looked up in it (the history logs grow every month, and reading
    their whole column each chunk grew with them); else the column is read once, as before.
    The same people go either way."""
    if indexed:
        return (
            f'DELETE FROM temp.m45_gone WHERE EXISTS (SELECT 1 FROM "{table}" '
            f'WHERE "{table}"."{column}" = temp.m45_gone.id)'
        )
    return (
        f'DELETE FROM temp.m45_gone WHERE id IN (SELECT "{column}" '
        f'FROM "{table}" WHERE "{column}" IS NOT NULL)'
    )


def prune_candidates(
    session: Session, played: int, keep: RetentionBalance, live: Iterable[int]
) -> int:
    """Each June (`PRUNE_MONTH`, the month `played`), drop the records of people who
    were only ever candidates and closed more than `candidate_people_months` ago (module
    docstring). `live`: the people in the state, never touched. Returns how many people
    lost their records."""
    if played % MONTHS_PER_YEAR != PRUNE_MONTH:
        return 0
    # M67r-A (review 11 #28): no `cutoff < 0` guard; a 2000 or 2008 game prunes before 2010
    # too (the query's `<= :cutoff` is the whole rule)
    cutoff = played - keep.candidate_people_months
    tables = {
        name
        for (name,) in session.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
    }
    named = [  # every foreign key to person.id (tables added later included) but their own
        (table.name, fk.parent.name)
        for table in Base.metadata.sorted_tables
        if table.name not in CANDIDATE_RECORDS and table.name in tables
        for fk in table.foreign_keys
        if fk.column.table.name == "person"
        and fk.column.name == "id"
        and (table.name, fk.parent.name) not in CANDIDATE_OWN
    ]
    leading = {table: _leading_columns(session, table) for table, _ in named}
    live_rows = [{"id": i} for i in live]
    session.flush()
    session.execute(text("DROP TABLE IF EXISTS temp.m45_gone"))
    session.execute(text("CREATE TEMP TABLE m45_gone (id INTEGER PRIMARY KEY, closed INTEGER)"))
    # M62's timing fix: the backlog is read in (closed, id) order a chunk at a time until a
    # batch of people survives the filters, not copied whole each June (a 2100 save's 79,000
    # took 140 ms before any delete); the same people as filtering it whole, in that order
    after: tuple[int, int] = (-(2**62), -(2**62))  # tunable-exempt: before any turn and id
    while True:
        chunk = session.execute(
            text(CANDIDATE_CHUNK),
            {"cutoff": cutoff, "closed": after[0], "id": after[1], "chunk": PRUNE_CHUNK},
        ).all()
        if not chunk:
            break
        after = (int(chunk[-1][1]), int(chunk[-1][0]))
        session.execute(
            text("INSERT OR IGNORE INTO temp.m45_gone (id, closed) VALUES (:id, :closed)"),
            [{"id": i, "closed": c} for i, c in chunk],
        )
        # anyone in the state, or whom another row names, is not only a candidate
        if live_rows:
            session.execute(text("DELETE FROM temp.m45_gone WHERE id = :id"), live_rows)
        for table, column in named:
            session.execute(text(_named_filter(table, column, column in leading[table])))
        survivors = int(session.scalar(text("SELECT count(*) FROM temp.m45_gone")) or 0)
        if survivors >= PRUNE_BATCH or len(chunk) < PRUNE_CHUNK:
            break
    session.execute(  # the longest-closed first, at most PRUNE_BATCH of them
        text(
            "DELETE FROM temp.m45_gone WHERE id NOT IN (SELECT id FROM temp.m45_gone "
            "ORDER BY closed, id LIMIT :batch)"
        ),
        {"batch": PRUNE_BATCH},
    )
    gone = int(session.scalar(text("SELECT count(*) FROM temp.m45_gone")) or 0)
    if gone:
        for name in CANDIDATE_RECORDS:
            if name in tables:
                session.execute(
                    text(f'DELETE FROM "{name}" WHERE person_id IN (SELECT id FROM temp.m45_gone)')
                )
    session.execute(text("DROP TABLE temp.m45_gone"))
    return gone


def _peaks_through(session: Session, month: int) -> Peaks:
    """Every company's highest `PEAK_KEYS` values over the months up to `month`."""
    peaks: Peaks = {}
    if month < HISTORY_START_TURN:  # M50: before the earliest start nothing was played
        return peaks
    columns = [func.max(func.json_extract(TurnSnapshotRow.kpis, f"$.{k}")) for k in PEAK_KEYS]
    for company_id, *values in session.execute(
        select(TurnSnapshotRow.company_id, *columns)
        .where(TurnSnapshotRow.turn <= month)
        .group_by(TurnSnapshotRow.company_id)
    ):
        for key, value in zip(PEAK_KEYS, values, strict=True):
            if value is not None:
                peaks[(company_id, key)] = value
    return peaks


def _thin_snapshots(session: Session, month: int, founded: dict[int, int], peaks: Peaks) -> None:
    rows = session.execute(
        select(TurnSnapshotRow.id, TurnSnapshotRow.company_id, TurnSnapshotRow.kpis).where(
            TurnSnapshotRow.turn == month
        )
    ).all()
    gone = []
    for row_id, company_id, kpis in rows:
        record = _sets_a_record(peaks, company_id, kpis)
        if month % 3 == QUARTER_END or record:
            continue
        start = founded.get(company_id)
        if start is not None and start <= month < start + FIRST_YEAR:
            continue
        gone.append(row_id)
    if gone:
        session.execute(delete(TurnSnapshotRow).where(TurnSnapshotRow.id.in_(gone)))


def _sets_a_record(peaks: Peaks, company_id: int, kpis: dict[str, object]) -> bool:
    """Whether a peak value this month beats every earlier month of the company; the month's
    values join the peaks (the kept rows hold every earlier record, so they are the true
    highs, as a query over the kept rows would find)."""
    record = False
    for key in PEAK_KEYS:
        value = kpis.get(key)
        if not isinstance(value, int | float) or isinstance(value, bool):
            continue
        best = peaks.get((company_id, key))
        if best is None or value > best:
            if value:
                record = True
            peaks[(company_id, key)] = value
    return record


def _summarise_log_year(session: Session, year: int) -> None:
    first, last = year * MONTHS_PER_YEAR, (year + 1) * MONTHS_PER_YEAR - 1
    where = (TurnLogRow.turn >= first, TurnLogRow.turn <= last)
    counts = session.execute(
        select(TurnLogRow.company_id, TurnLogRow.kind, func.count())
        .where(*where)
        .group_by(TurnLogRow.company_id, TurnLogRow.kind)
        .order_by(TurnLogRow.company_id, TurnLogRow.kind)
    ).all()
    if not counts:
        return
    session.execute(
        insert(TurnLogSummaryRow),
        [{"year": year, "company_id": c, "kind": k, "items": n} for c, k, n in counts],
    )
    session.execute(delete(TurnLogRow).where(*where))


def archive_news(
    session: Session,
    before: Iterable[WorldNews],
    after: Iterable[WorldNews],
    keep: RetentionBalance,
) -> None:
    """Major items that left the state's World news this month, kept in the archive."""
    still = {n.id for n in after}
    major = set(keep.major_news)
    leaving = [n for n in before if n.id not in still and n.kind in major]
    if not leaving:
        return
    known = set(
        session.scalars(
            select(WorldNewsArchiveRow.id).where(
                WorldNewsArchiveRow.id.in_([n.id for n in leaving])
            )
        )
    )
    rows = [asdict(n) for n in leaving if n.id not in known]
    if rows:
        session.execute(insert(_archive()), rows)


def _archive() -> Table:
    table: Table = WorldNewsArchiveRow.__table__  # type: ignore[assignment]
    return table


def archived_news(session: Session) -> list[WorldNews]:
    """The archive, oldest first (World news shows it after the state's items); none in a
    save from before 0054."""
    from tst.db.state_io import has_table

    if not has_table(session, WorldNewsArchiveRow):
        return []
    return [
        WorldNews(
            id=r.id,
            turn=r.turn,
            kind=r.kind,  # type: ignore[arg-type]
            message=r.message,
            company_id=r.company_id,
            other_id=r.other_id,
            region=r.region,
            good=r.good,
        )
        for r in session.scalars(select(WorldNewsArchiveRow).order_by(WorldNewsArchiveRow.id))
    ]
