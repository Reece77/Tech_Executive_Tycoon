"""M78's API (docs/formulas.md 72): an MVNO, a network in one city, and the scale previews."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from fastapi.testclient import TestClient

from tests.helpers import answer_events
from tests.integration.test_api_hiring import Client
from tests.integration.test_m53_telecom_api import _save
from tst.api.app import create_app
from tst.config import Settings, get_settings
from tst.db.repository import open_session
from tst.db.state_io import load_state, sync_state
from tst.loader import LoadedData
from tst.sim.finserv.models import Bank

NA = "north_america"


def test_an_mvno_and_a_city_network_through_the_api(tmp_path: Path, loaded: LoadedData) -> None:
    saves = tmp_path / "saves"
    path, _ = _save(saves, loaded)
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(save_dir=saves)
    with TestClient(app) as c:
        api = Client(c)
        base = f"/api/saves/{path.name.removesuffix('.tst.sqlite')}"
        answer_events(path, loaded)
        api.post(f"{base}/advance")
        body = api.get(f"{base}/telecom")
        offer = next(m for m in body["mvnos"] if m["region"] == NA)
        assert offer["host"] is None and offer["hosts"] and offer["has_line"]
        assert 0 < offer["wholesale_cents"] < 4000
        signed = api.post(f"{base}/telecom/mvno/{NA}", {"host_id": offer["hosts"][0]["company_id"]})
        mine = next(m for m in signed["telecom"]["mvnos"] if m["region"] == NA)
        assert mine["host"] == offer["hosts"][0]["name"]
        region = next(r for r in signed["telecom"]["regions"] if r["region"] == NA)
        assert region["coverage"] == 0.0 and region["hosted_coverage"] == offer["coverage"]

        austin = next(x for x in body["cities"] if x["city"] == "austin")
        low = next(x for x in austin["bands"] if x["band"] == "low")
        assert low["problem"] is None and 0 < low["sites"] < 100
        leased = api.post(f"{base}/telecom/cities/austin/spectrum", {"band": "low"})
        (lic,) = leased["telecom"]["licences"]
        assert lic["area_label"] == "Austin" and lic["paid_cents"] == low["price_cents"]
        api.post(f"{base}/telecom/cities/austin/spectrum", {"band": "low"}, 400)
        api.post(f"{base}/telecom/cities/shenzhen/spectrum", {"band": "low"}, 400)

        answer_events(path, loaded)
        api.post(f"{base}/advance")
        subs = next(r for r in api.get(f"{base}/telecom")["regions"] if r["region"] == NA)
        assert subs["mobile_subscribers"] > 0
        ended = c.delete(f"{base}/telecom/mvno/{NA}")
        assert ended.status_code == 200
        assert (
            next(m for m in ended.json()["telecom"]["mvnos"] if m["region"] == NA)["host"] is None
        )


def test_the_scale_preview_through_the_api(tmp_path: Path, loaded: LoadedData) -> None:
    saves = tmp_path / "saves"
    path, _ = _save(saves, loaded)
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(save_dir=saves)
    with TestClient(app) as c:
        api = Client(c)
        base = f"/api/saves/{path.name.removesuffix('.tst.sqlite')}"
        before = path.read_bytes()
        city = api.post(f"{base}/scale-preview", {"kind": "city", "city": "austin", "band": "low"})
        assert city["scale_text"].endswith("customers") and city["text"]
        assert city["need_cents"] >= city["capex_cents"] > 0 and city["cash_cents"] > 0
        assert city["assumptions"] and city["smaller"]
        plant = api.post(f"{base}/scale-preview", {"kind": "drug_plant", "what": "api"})
        assert plant["limit_text"] is None  # nothing limits it, and JSON has no infinity
        api.post(f"{base}/scale-preview", {"kind": "charter"}, 400)
        api.post(f"{base}/scale-preview", {"kind": "mine"}, 422)
        assert path.read_bytes() == before  # a preview changes nothing


def test_a_parents_options_through_the_api(tmp_path: Path, loaded: LoadedData) -> None:
    """72.5: the runway beside a bank, and a dividend, a stake sale, a loan and the sale."""
    saves = tmp_path / "saves"
    path, _ = _save(saves, loaded)
    with open_session(path) as session:
        state = load_state(session)
        bank = Bank(
            id=1,
            company_id=state.player.id,
            region=NA,
            status="chartered",
            applied_turn=0,
            reserves_cents=30_000_000_000,
            capital_in_cents=30_000_000_000,
        )
        banks = (*state.finserv.banks, bank)
        after = state.evolve(finserv=replace(state.finserv, banks=banks))
        sync_state(session, state, after)
        session.commit()
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(save_dir=saves)
    with TestClient(app) as c:
        api = Client(c)
        base = f"/api/saves/{path.name.removesuffix('.tst.sqlite')}"
        answer_events(path, loaded)
        region = next(r for r in api.get(f"{base}/finserv")["bank"]["regions"] if r["region"] == NA)
        assert region["charter_deposits_cents"] is None or region["charter_deposits_cents"] > 0
        got = api.get(f"{base}/runway")
        (unit,) = got["units"]
        assert unit["kind"] == "bank" and unit["share"] == 1.0 and unit["dividend_cents"] > 0
        assert got["loan_max_cents"] > 0 and got["warned_months"] == []
        ask = {"kind": "bank", "id": 1, "amount_cents": 1_000_000_000}
        cash = api.post(f"{base}/runway/dividend", ask)["runway"]["cash_cents"]
        assert cash == got["cash_cents"] + 1_000_000_000
        sold = api.post(f"{base}/runway/bank-stake", {"bank_id": 1, "stake": 0.25})
        assert sold["runway"]["units"][0]["share"] == 0.75
        offer = next(
            o for o in api.get(f"{base}/finance/loans")["offers"] if o["instrument"] == "unit_loan"
        )
        assert offer["eligible"] and offer["max_cents"] == sold["runway"]["loan_max_cents"]
        api.post(f"{base}/runway/sell", {"kind": "insurer", "id": 5}, 400)
        out = api.post(f"{base}/runway/sell", {"kind": "bank", "id": 1})
        assert out["runway"]["units"] == [] and out["runway"]["cash_cents"] > cash
