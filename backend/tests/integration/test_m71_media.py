"""M71 sub-task 5: media in the interface (playtest 7 bugs 23 and 24).

Bug 23: Overrule was one click with nothing said about its cost. The studio now carries each
action's morale cost over every ego (the lead's own ego stays hidden), for the confirmation.
Bug 24: a series green-lit before the streaming service existed went out licensed, so the service
showed "engagement 0.00" for six years with nothing saying why. The engine is right (only titles
on the service feed it, formulas 65.3); the service now says how many titles feed it and how many
are licensed out.
"""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from tests.helpers import answer_events
from tests.integration.test_api_hiring import Client
from tests.integration.test_m55_media_api import _save
from tst.api.app import create_app
from tst.config import Settings, get_settings
from tst.loader import LoadedData


def test_overrule_costs_are_shown_before_confirming(tmp_path: Path, loaded: LoadedData) -> None:
    saves = tmp_path / "saves"
    path, _ = _save(saves, loaded)
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(save_dir=saves)
    tb = loaded.balance.media.talent
    with TestClient(app) as c:
        api = Client(c)
        base = f"/api/saves/{path.name.removesuffix('.tst.sqlite')}"
        actions = {a["key"]: a for a in api.get(f"{base}/media")["studio"]["lead_actions"]}
    assert set(actions) == {"overrule", "cut", "move"}
    o = actions["overrule"]
    assert o["morale_max"] == tb.overrule_morale
    assert o["morale_min"] == tb.overrule_morale / 20
    assert o["morale_typical"] == tb.overrule_morale / 2
    assert o["reach_pct"] == round(tb.overrule_reach * 100, 1)
    assert o["walk_below"] == tb.walk_morale
    assert actions["cut"]["morale_max"] == tb.cut_morale and actions["cut"]["reach_pct"] == 0


def test_the_service_says_what_feeds_its_engagement(tmp_path: Path, loaded: LoadedData) -> None:
    saves = tmp_path / "saves"
    path, pid = _save(saves, loaded)
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(save_dir=saves)
    with TestClient(app) as c:
        api = Client(c)
        base = f"/api/saves/{path.name.removesuffix('.tst.sqlite')}"
        kinds = api.get(f"{base}/media")["studio"]["kinds"]
        series = next(k for k in kinds if k["key"] == "series")
        green = {
            "kind": "series",
            "budget_cents": series["typical_budget_cents"],
            "lead_person_id": None,
        }
        # the playtest's series: no window chosen, so licensed out
        api.post(f"{base}/media/titles", {**green, "name": "Licensed", "window": "licensed"})
        for _ in range(series["dev_months"] + 1):
            answer_events(path, loaded)
            api.post(f"{base}/advance")
        (service,) = api.get(f"{base}/media")["streaming"]["services"]
        assert service["engagement"] < 0.005  # shown as 0.00: nothing of ours is on it
        assert service["own_titles"] == 0 and service["licensed_titles"] == 1
        answer_events(path, loaded)
        api.post(
            f"{base}/media/titles",
            {**green, "name": "Own", "window": "own", "service_product_id": pid},
        )
        for _ in range(series["dev_months"] + 1):
            answer_events(path, loaded)
            api.post(f"{base}/advance")
        (service,) = api.get(f"{base}/media")["streaming"]["services"]
    assert service["own_titles"] == 1 and service["licensed_titles"] == 1
    assert service["engagement"] >= 0.005, "a title on the service feeds its engagement"
