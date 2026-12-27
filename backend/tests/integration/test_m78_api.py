"""M78's API (docs/formulas.md 72): an MVNO, a network in one city, and the scale previews."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from tests.helpers import answer_events
from tests.integration.test_api_hiring import Client
from tests.integration.test_m53_telecom_api import _save
from tst.api.app import create_app
from tst.config import Settings, get_settings
from tst.loader import LoadedData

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
