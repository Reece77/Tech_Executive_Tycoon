"""M72's migration 0076: a stored -1 "never" becomes null (R12-15, R12-37), and the save loads it
as None. A record whose turn really is -1 can't be told apart in a save from before M72; those
saves stored -1 only as "never" in practice (a pre-2010 recall or failed study ending exactly at
December 2009)."""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import text

from tst.db import migrate
from tst.db.repository import create_save, load_state, open_session
from tst.db.session import make_engine
from tst.loader import LoadedData


def test_upgrade_to_0076_turns_minus_one_into_never(tmp_path: Path, loaded: LoadedData) -> None:
    path = create_save(
        "m72", 5, "funded_spinout", company_name="M72 Co", data=loaded, save_dir=tmp_path
    )
    migrate.downgrade(path, "0075_m70")
    design = {"product_id": 7, "use": "cardiac_rhythm", "redesign_until": -1}
    drug = {"programme_id": 3, "list_cents": 100, "support": 1.0, "launched_turn": 0,
            "blocked_until": -1}  # fmt: skip
    engine = make_engine(path)
    with engine.begin() as conn:
        conn.execute(
            text("INSERT INTO medical_record (n, kind, data) VALUES (1, 'med_designs', :d)"),
            {"d": json.dumps(design)},
        )
        conn.execute(
            text("INSERT INTO pharma_record (n, kind, data) VALUES (1, 'pharma_drugs', :d)"),
            {"d": json.dumps(drug)},
        )
    engine.dispose()
    assert migrate.ensure_current(path) is not None
    with open_session(path) as session:
        state = load_state(session)
    assert [d.redesign_until for d in state.med_designs] == [None]
    assert [d.blocked_until for d in state.pharma_drugs] == [None]
    migrate.downgrade(path, "0075_m70")
    engine = make_engine(path)
    with engine.connect() as conn:
        raw = conn.execute(text("SELECT data FROM medical_record")).scalar()
    engine.dispose()
    assert json.loads(raw)["redesign_until"] == -1
