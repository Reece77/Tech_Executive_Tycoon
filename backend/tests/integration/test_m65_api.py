"""M65 through the API: the new-game screen's three ways in (a tutorial chapter, a guided and an
expert game), chapters opening one after another from the app-wide results file, a tutorial
save's steps and coach, the first-unlock cards and the help level changed during a game."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tst.api.app import create_app
from tst.config import Settings, get_settings
from tst.db.repository import read_session, read_state
from tst.profile import results as kept


@pytest.fixture
def save_dir(tmp_path: Path) -> Path:
    return tmp_path / "saves"


@pytest.fixture
def client(save_dir: Path) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(save_dir=save_dir)
    with TestClient(app) as c:
        yield c


def _create(client: TestClient, name: str, **extra: object) -> str:
    body = {"name": name, "seed": 5, "scenario": "garage_bootstrap", "company_name": "Kestrel"}
    body.update(extra)
    r = client.post("/api/saves", json=body)
    assert r.status_code == 201, r.text
    return str(r.json()["save_id"])


def _complete(save_dir: Path, chapter: str) -> None:
    """A success for a chapter in the results file, as a won tutorial save leaves one."""
    stored = kept.load(save_dir)
    stored.setdefault(f"tutorial/{chapter}", {})["done"] = {"result": "success"}
    kept._write(kept.results_path(save_dir), kept.profile_name(), stored)


def test_five_chapters_each_playable_alone(client: TestClient, save_dir: Path) -> None:
    """M71 (playtest 7, card 1): every chapter is open from the start, as the card says
    ("each chapter ... can be played alone"); M65 opened them one after another."""
    out = client.get("/api/tutorial").json()
    keys = [c["key"] for c in out["chapters"]]
    assert keys == ["found_and_ship", "series_a", "rival_war", "scale_to_ipo", "first_acquisition"]
    assert [c["unlocked"] for c in out["chapters"]] == [True] * 5
    assert out["chapters"][0]["label"] == "Found and ship"  # no double numbering
    assert all(c["steps"] for c in out["chapters"])
    assert all(c["achievement"]["key"].startswith("tutorial_") for c in out["chapters"])
    assert out["graduate"]["earned"] is False
    # chapter 3 starts with nothing completed (it was refused with 400 before M71)
    _create(client, "t3", tutorial="rival_war")
    _complete(save_dir, "found_and_ship")
    out = client.get("/api/tutorial").json()
    assert out["chapters"][0]["completed"] and out["chapters"][0]["achievement"]["earned"]
    _create(client, "t2", tutorial="series_a")
    for key in keys[1:]:
        _complete(save_dir, key)
    assert client.get("/api/tutorial").json()["graduate"]["earned"] is True


def test_tutorial_chapters_are_not_scenarios(client: TestClient) -> None:
    meta = client.get("/api/meta/new-game").json()
    assert not any(h["key"].startswith("tutorial") for h in meta["historical"])
    cards = client.get("/api/scenarios").json()["scenarios"]
    assert not any(c["key"].startswith("tutorial") for c in cards)
    r = client.post(
        "/api/saves",
        json={"name": "x", "seed": 1, "scenario": "garage_bootstrap", "company_name": "K",
              "historical": "tutorial/found_and_ship"},
    )  # fmt: skip
    assert r.status_code == 400
    r = client.post(
        "/api/saves",
        json={"name": "x", "seed": 1, "scenario": "garage_bootstrap", "company_name": "K",
              "tutorial": "no_such_chapter"},
    )  # fmt: skip
    assert r.status_code in (400, 404)


def test_a_chapter_save_has_its_steps_and_coach(client: TestClient, save_dir: Path) -> None:
    save = _create(client, "ch1", tutorial="found_and_ship")
    with read_session(save_dir / f"{save}.tst.sqlite") as session:
        state = read_state(session)
    assert state.mode is not None and state.mode.scenario == "tutorial/found_and_ship"
    out = client.get(f"/api/saves/{save}/tutorial").json()
    assert out["in_tutorial"] is True and out["chapter"]["number"] == 1
    assert out["intro"] and out["coach"] and out["result"] is None
    assert [s["done"] for s in out["chapter"]["steps"]] == [False, False, False]
    assert out["coach"] == out["chapter"]["steps"][0]["hint"]
    assert out["next_chapter"] == "series_a"
    # the coach replaces Getting started in a chapter
    assert client.get(f"/api/saves/{save}/getting-started").json()["visible"] is False
    assert client.get(f"/api/saves/{save}/help-level").json() == {"level": "guided"}
    client.put(f"/api/saves/{save}/help-level", json={"level": "expert"})
    quiet = client.get(f"/api/saves/{save}/tutorial").json()
    assert quiet["coach"] is None and quiet["chapter"]["steps"]
    # an ordinary game is not a tutorial
    other = _create(client, "plain")
    assert client.get(f"/api/saves/{other}/tutorial").json() == {
        "in_tutorial": False, "chapter": None, "intro": None, "coach": None, "months_left": None,
        "result": None, "next_chapter": None, "next_label": None, "rival_name": None,
    }  # fmt: skip


def test_help_level_is_chosen_at_new_game_and_changed_in_settings(client: TestClient) -> None:
    guided = _create(client, "g")
    expert = _create(client, "e", help_level="expert")
    assert client.get(f"/api/saves/{guided}/help-level").json()["level"] == "guided"
    assert client.get(f"/api/saves/{expert}/help-level").json()["level"] == "expert"
    # Getting started shows in a guided game only
    assert client.get(f"/api/saves/{expert}/getting-started").json()["visible"] is False
    r = client.put(f"/api/saves/{expert}/help-level", json={"level": "guided"})
    assert r.status_code == 200
    assert client.get(f"/api/saves/{expert}/help-level").json()["level"] == "guided"
    assert client.put(f"/api/saves/{guided}/help-level", json={"level": "x"}).status_code == 422
    assert client.get("/api/saves/missing/help-level").status_code == 404


def test_cards_cover_every_system_and_show_once(client: TestClient) -> None:
    save = _create(client, "cards")
    out = client.get(f"/api/saves/{save}/cards").json()
    assert out["level"] == "guided"
    keys = {c["key"] for c in out["cards"]}
    assert "telecom" in keys and "conversations" in keys
    assert all(c["what"] and c["why"] and c["first_step"] for c in out["cards"])
    # a new game has opened nothing beyond the always-open systems
    assert out["pending"] == []
    r = client.post(f"/api/saves/{save}/cards/seen", json={"keys": ["telecom", "bogus"]})
    assert r.status_code == 200
    expert = _create(client, "cards-e", help_level="expert")
    assert client.get(f"/api/saves/{expert}/cards").json()["pending"] == []


def test_cards_show_only_where_the_player_chose_guided(client: TestClient, save_dir: Path) -> None:
    """A save without a chosen level (made before M65, or by a tool) shows no card; once the
    player chooses Guided, a system announced in the last three months shows once."""
    from tst.db import unlocks as unlocks_db
    from tst.db.repository import open_session
    from tst.sim import unlocks

    save = _create(client, "unasked")
    with open_session(save_dir / f"{save}.tst.sqlite") as session, session.begin():
        state = read_state(session)
        offices = unlocks.BY_KEY["offices"]
        session.add(unlocks_db._row(state.player.id, state.turn, offices, "a test"))
    assert client.get(f"/api/saves/{save}/help-level").json()["level"] == "guided"
    assert client.get(f"/api/saves/{save}/cards").json()["pending"] == []
    client.put(f"/api/saves/{save}/help-level", json={"level": "guided"})
    pending = client.get(f"/api/saves/{save}/cards").json()["pending"]
    assert [c["key"] for c in pending] == ["offices"]
    after = client.post(f"/api/saves/{save}/cards/seen", json={"keys": ["offices"]}).json()
    assert after["pending"] == []
