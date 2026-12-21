"""M71 sub-task 5 (review 12 item 17; playtest 7 bugs 17 and 18).

- Bug 18: "Starting a custom game takes about 6 minutes with only a spinner." A start that
  plays the world's months first can now be begun as a job that reports each month.
- Bug 17: "Estimate the difficulty never finishes." The estimate now says which seed and month
  it has reached, and it can be cancelled."""

from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tst.api.app import create_app
from tst.config import Settings, get_settings

POLL_S = 0.2  # a poll's pause: the test waits on the job's state, not on a time
POLLS = 3000  # an upper bound on polls, so a hung job fails rather than hangs the run


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(save_dir=tmp_path / "saves")
    with TestClient(app) as c:
        yield c


def _until(client: TestClient, url: str, done: Any) -> dict[str, Any]:
    for _ in range(POLLS):
        out: dict[str, Any] = client.get(url).json()
        if done(out):
            return out
        time.sleep(POLL_S)
    raise AssertionError(f"{url} never finished")


def test_a_start_that_plays_the_world_reports_its_months(client: TestClient) -> None:
    body = {
        "name": "sandbox-2011",
        "seed": 5,
        "scenario": "garage_bootstrap",
        "company_name": "Kestrel",
        "sandbox": {"start_year": 2011, "rivals": "all", "eras": "historical"},
    }
    r = client.post("/api/save-starts", json=body)
    assert r.status_code == 202, r.text
    seen: list[int] = []

    def finished(out: dict[str, Any]) -> bool:
        seen.append(out["months_done"])
        return out["status"] != "running"

    out = _until(client, f"/api/save-starts/{r.json()['job_id']}", finished)
    assert out["status"] == "done", out
    assert out["months_total"] == 12 and out["months_done"] == 12
    assert out["month_label"] == "Jan 2011"
    assert out["save"]["save_id"] == "sandbox-2011" and out["save"]["mode"] == "sandbox"
    assert seen == sorted(seen)  # it only moves forward
    assert client.get("/api/saves").json()[0]["save_id"] == out["save"]["save_id"]
    assert client.get("/api/save-starts/nope").status_code == 404


def test_a_failed_start_says_why(client: TestClient) -> None:
    body = {"name": "x", "seed": 5, "scenario": "no_such_start", "company_name": "K"}
    r = client.post("/api/save-starts", json=body)
    out = _until(
        client, f"/api/save-starts/{r.json()['job_id']}", lambda o: o["status"] != "running"
    )
    assert out["status"] == "failed" and "no_such_start" in (out["error"] or "")


def test_the_estimate_shows_where_it_is_and_can_be_cancelled(client: TestClient) -> None:
    spec = client.get("/api/editor/open/ev_maker").json()
    spec["key"] = "ev-estimate"
    r = client.post("/api/editor/difficulty", json=spec)
    assert r.status_code == 202, r.text
    job = r.json()["job_id"]
    url = f"/api/editor/difficulty/{job}"
    at = _until(client, url, lambda o: o["month_label"] is not None)
    assert at["status"] == "running" and at["seed_now"] == at["seeds"][0]
    assert at["building"] is True  # the world to January 2016 comes first
    assert client.delete(url).json()["job_id"] == job
    out = _until(client, url, lambda o: o["status"] != "running")
    assert out["status"] == "cancelled"
    assert client.delete("/api/editor/difficulty/nope").status_code == 404
    again = client.post("/api/editor/difficulty", json=spec).json()
    assert again["job_id"] != job  # a cancelled estimate is not rejoined
    client.delete(f"/api/editor/difficulty/{again['job_id']}")
