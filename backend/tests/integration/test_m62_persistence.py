"""M62 (0073_m62): every rival-strategy record is written and read back exactly, and a
collection that changes is rewritten whole."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from tst.db.repository import create_save, open_session
from tst.db.state_io import load_state, sync_state
from tst.loader import LoadedData
from tst.sim.rivals.strategy.models import (
    CopyLaunch,
    PriceWar,
    Relation,
    RelationEvent,
    RivalStrategy,
    StrategyState,
)


def test_strategy_records_round_trip(tmp_path: Path, loaded: LoadedData) -> None:
    path = create_save(
        "m62", 4, "funded_spinout", company_name="Co", data=loaded, save_dir=tmp_path
    )
    records = StrategyState(
        strategies=(RivalStrategy(3, "harvester", 204, 2, 216, 0.25, 77),),
        relations=(Relation(1, 3, -32.5), Relation(3, 9, 15.0)),
        events=(RelationEvent(200, 1, 3, "hostile_bid"), RelationEvent(210, 9, 3, "licence")),
        wars=(PriceWar(3, 1, 40, "smb", 205, 216),),
        copies=(CopyLaunch(3, None, 41, "consumers", 206, 224),),
    )
    with open_session(path) as session, session.begin():
        before = load_state(session)
        assert before.rival_strategy == StrategyState()
        sync_state(session, before, replace(before, rival_strategy=records))
    with open_session(path) as session:
        assert load_state(session).rival_strategy == records
    changed = replace(records, relations=(Relation(1, 3, -24.0),), copies=())
    with open_session(path) as session, session.begin():
        before = load_state(session)
        sync_state(session, before, replace(before, rival_strategy=changed))
    with open_session(path) as session:
        assert load_state(session).rival_strategy == changed
