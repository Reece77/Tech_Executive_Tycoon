"""M67r-A sub-task 7 (review 11 #28, F26, C16): June's candidate prune works before 2010 (a
2000 or 2008 game prunes from its first Junes), and its chunk query is served by an index with
no scan and no temporary sort on a migrated save."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import select, text, update

from tests.integration.test_m45_retention import _played, _skills
from tst.db import history
from tst.db.models import CandidateRow
from tst.db.repository import load_state, open_session
from tst.loader import LoadedData


def test_june_prunes_before_2010(tmp_path: Path, loaded: LoadedData) -> None:
    path = _played(tmp_path, loaded)
    keep = loaded.balance.retention.model_copy(update={"candidate_people_months": 1})
    with open_session(path) as session, session.begin():
        opened = list(
            session.scalars(select(CandidateRow.person_id).where(CandidateRow.status == "open"))
        )[:5]
        session.execute(
            update(CandidateRow)
            .where(CandidateRow.person_id.in_(opened))
            .values(status="expired", resolved_turn=-40)  # closed in 2006
        )
        live = {p.id for p in load_state(session).people}
        gone = [p for p in opened if p not in live]
        assert gone
        june_2009 = -7
        assert june_2009 % 12 == history.PRUNE_MONTH
        assert history.prune_candidates(session, june_2009, keep, live) == len(gone)
        assert not any(_skills(session, p) for p in gone)


def test_the_chunk_query_reads_an_index(tmp_path: Path, loaded: LoadedData) -> None:
    path = _played(tmp_path, loaded, months=1)
    with open_session(path) as session:
        plan = [
            str(row[-1])
            for row in session.execute(
                text("EXPLAIN QUERY PLAN " + history.CANDIDATE_CHUNK),
                {"cutoff": 100, "closed": -(2**62), "id": -(2**62), "chunk": 500},
            )
        ]
    assert any("ix_candidate_closed" in step for step in plan), plan
    assert not any(step.startswith("SCAN c") or "TEMP B-TREE" in step for step in plan), plan
