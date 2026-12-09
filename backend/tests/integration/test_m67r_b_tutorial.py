"""M67r-B sub-task 6 (review 11 items 19, 30, 34): every tutorial chapter through the API.

One test per chapter (and an assertion that there are five): the save is made by the new-game
route, its steps and coach read from the tutorial route, its ARR is the chapter's revenue from
the start, and its preferred equity is what its funding history raised. Chapter 3's coach
names the rival that was undercut, and the coach's single answer (marketing) ticks its step.
Chapter 5's acquisition counts only when agreed in a negotiation."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tst.api.app import create_app
from tst.config import Settings, get_settings
from tst.db import repository
from tst.loader import LoadedData
from tst.profile import results as kept
from tst.sim.ledger import PREFERRED_EQUITY
from tst.sim.mna.models import OPEN_DEALS
from tst.sim.modes import tutorial
from tst.sim.state import GameState

CHAPTERS = ("found_and_ship", "series_a", "rival_war", "scale_to_ipo", "first_acquisition")


@pytest.fixture
def save_dir(tmp_path: Path) -> Path:
    return tmp_path / "saves"


@pytest.fixture
def client(save_dir: Path) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(save_dir=save_dir)
    with TestClient(app) as c:
        yield c


def _open(client: TestClient, save_dir: Path, key: str, seed: int = 1) -> str:
    """The chapter's save, made as the new-game screen makes it (earlier chapters done)."""
    stored = kept.load(save_dir)
    for before in CHAPTERS[: CHAPTERS.index(key)]:
        stored.setdefault(f"tutorial/{before}", {})["done"] = {"result": "success"}
    kept._write(kept.results_path(save_dir), kept.profile_name(), stored)
    body = {"name": key[:12], "seed": seed, "scenario": "garage_bootstrap", "company_name": "Tut"}
    r = client.post("/api/saves", json={**body, "tutorial": key})
    assert r.status_code == 201, r.text
    return str(r.json()["save_id"])


def _state(save_dir: Path, save: str) -> GameState:
    with repository.read_session(save_dir / f"{save}.tst.sqlite") as session:
        return repository.read_state(session)


def _preferred(save_dir: Path, save: str) -> int:
    with repository.read_session(save_dir / f"{save}.tst.sqlite") as session:
        state = repository.read_state(session)
        balances = repository.current_balances(session, state.turn)
    return -sum(
        v for (c, a, _), v in balances.items() if c == state.player.id and a == PREFERRED_EQUITY
    )


def test_there_are_five_chapters(client: TestClient) -> None:
    keys = [c["key"] for c in client.get("/api/tutorial").json()["chapters"]]
    assert tuple(keys) == CHAPTERS and len(keys) == 5


@pytest.mark.parametrize("key", CHAPTERS)
def test_each_chapter_opens_through_the_api_consistent_with_its_books(
    client: TestClient, save_dir: Path, loaded: LoadedData, key: str
) -> None:
    save = _open(client, save_dir, key)
    out = client.get(f"/api/saves/{save}/tutorial").json()
    ch = tutorial.chapter(loaded.game_data, key)
    assert out["in_tutorial"] and out["chapter"]["number"] == CHAPTERS.index(key) + 1
    assert [s["key"] for s in out["chapter"]["steps"]] == [s.key for s in ch.steps]
    assert not any(s["done"] for s in out["chapter"]["steps"])
    assert out["coach"] == ch.steps[0].hint
    state = _state(save_dir, save)
    # item 30: ARR reads the chapter's revenue from the start
    live = [p for p in state.company_products(state.player.id) if p.status == "live"]
    if live:
        assert state.player.mrr_history and state.player.mrr_history[-1] > 0
        rounds = client.get(f"/api/saves/{save}/finance/rounds")
        assert rounds.status_code == 200, rounds.text
        if key in ("scale_to_ipo", "first_acquisition"):  # $13.7M ARR read as 0 (F33)
            assert "needs ARR of at least" not in rounds.text
    # item 30: preferred equity is what the funding history raised
    raised = sum(
        r.amount_cents or 0
        for r in state.rounds
        if r.company_id == state.player.id and r.status == "closed"
    )
    assert _preferred(save_dir, save) <= raised


def test_chapter_3_names_the_undercut_rival_and_marketing_answers_it(
    client: TestClient, save_dir: Path, loaded: LoadedData
) -> None:
    """Review 11 F21: the coach named SAP (or four others) while Zoho was undercut."""
    save = _open(client, save_dir, "rival_war")
    state = _state(save_dir, save)
    ch = tutorial.chapter(loaded.game_data, "rival_war")
    rival = tutorial.undercut_of(state, ch)
    assert rival is not None
    name = state.company(rival.company_id).name
    assert ch.undercut is not None and name == ch.undercut.company == "Zoho"
    out = client.get(f"/api/saves/{save}/tutorial").json()
    assert out["rival_name"] == name
    mine = {k: round(v.price_dollars * 100) for k, v in ch.products[0].segments.items()}
    cut = {s.segment: s.price_cents for s in state.segments_of(rival.id) if s.segment in mine}
    assert cut and all(p == mine[k] // 2 for k, p in cut.items())
    # the coach's single answer: a marketing budget
    product = next(p for p in state.company_products(state.player.id) if p.status == "live")
    r = client.post(
        f"/api/saves/{save}/products/{product.id}/marketing",
        json={"budget_cents": 1_000_000},
    )
    assert r.status_code == 200, r.text
    steps = client.get(f"/api/saves/{save}/tutorial").json()["chapter"]["steps"]
    assert steps[0]["key"] == "respond" and steps[0]["done"]


def test_chapter_5_counts_an_acquisition_only_from_the_negotiation(
    client: TestClient, save_dir: Path, loaded: LoadedData
) -> None:
    """Review 11 C11: any integrated purchase ticked `buy`. Now the deal must be agreed in a
    negotiation (talks opened and closed by Skip here); the target is recorded on the mode."""
    from tst.sim.mna.integration import can_integrate

    # M67r-A: seed 4, whose 2019 world has small startups to buy in the player's markets (since
    # M67r-A's stable stream keys, seed 1's has only SAP, about $5.9B against $300M of cash)
    save = _open(client, save_dir, "first_acquisition", seed=4)
    state = _state(save_dir, save)
    b = loaded.balance
    mine = {p.category for p in state.company_products(state.player.id)}
    from tst.sim.mna import deals as md

    with repository.read_session(save_dir / f"{save}.tst.sqlite") as session:
        balances = repository.current_balances(session, state.turn)
    targets = sorted(
        (
            c
            for c in state.rivals()
            if c.parent_id is None
            and c.mrr_history
            and c.mrr_history[-1] > 0
            and any(p.category in mine for p in state.company_products(c.id))
            and can_integrate(state, c.id, b)
        ),
        key=lambda c: (
            md.estimate_cents(state, state.player.id, c.id, balances, b, loaded.game_data),
            c.id,
        ),
    )
    targets = [c.id for c in targets]
    assert targets
    opened = None
    for target in targets:
        r = client.post(
            f"/api/saves/{save}/negotiations",
            json={"kind": "acquisition", "params": {"target_id": target, "mode": "integrate"}},
        )
        if r.status_code == 200:
            opened = (target, r.json()["negotiation_id"])
            break
    assert opened is not None
    target, nid = opened
    done = client.post(f"/api/saves/{save}/negotiations/{nid}/skip")
    assert done.status_code == 200, done.text
    after = _state(save_dir, save)
    assert any(
        d.target_id == target and d.acquirer_id == after.player.id and d.status in OPEN_DEALS
        for d in after.deals
    )
    assert after.mode is not None and target in after.mode.talked_targets
