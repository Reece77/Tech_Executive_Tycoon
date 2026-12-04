"""M65 sub-task 0: History's timeline on a long game's save shape (M64 audit finding 1).

The audit's save (`tools/v6_save.py <dir> audit --strategy full_integrator --turns 200 --seed 1`)
held a `make_offer` decision whose payload had `salary_cents: null`: the key was present, so
`p.get("salary_cents", 0)` returned None and `int(None)` failed the timeline with HTTP 500.
Here a small save is given that shape (and nulls in every other money field History formats)
and the timeline must load."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from tst.api.app import create_app
from tst.config import Settings, get_settings
from tst.db import repository
from tst.db.models import DecisionLogRow
from tst.loader import LoadedData

SAVE = "longshape"
NULL_MONEY = {
    "make_offer": {"candidate_id": 1, "salary_cents": None, "equity_bp": 0},
    "give_raise": {"person_id": 1, "salary_cents": None},
    "set_price": {"product_id": 1, "segment": "smb", "price_cents": None},
    "set_marketing": {"product_id": 1, "budget_cents": None},
    "raise_safe": {"amount_cents": None, "cap_cents": None},
    "secondary_offering": {"shares": None},
}


def test_timeline_loads_with_null_money_in_logged_decisions(
    loaded: LoadedData, tmp_path: Path
) -> None:
    path = repository.create_save(
        SAVE, 3, "funded_spinout", company_name="Longshape", data=loaded, save_dir=tmp_path
    )
    with repository.open_session(path) as session, session.begin():
        for seq, (kind, payload) in enumerate(NULL_MONEY.items(), start=1):
            session.add(
                DecisionLogRow(
                    turn=0, company_id=1, kind=kind, payload=payload, seq=seq, source="player"
                )
            )
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(save_dir=tmp_path)
    with TestClient(app) as client:
        res = client.get(f"/api/saves/{SAVE}/history/timeline", params={"limit": 100})
    assert res.status_code == 200, res.text
    titles = {r["title"] for r in res.json()["rows"] if r["key"].startswith("decision-")}
    # an offer with no salary logged reads as an offer, not as "$0 a year"
    assert any(t.startswith("Made ") and t.endswith(" an offer") for t in titles), titles
    assert "Sold 0 new shares" in titles
