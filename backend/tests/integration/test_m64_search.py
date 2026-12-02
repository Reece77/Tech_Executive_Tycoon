"""M64 global search (docs/ui/components.md): `/api/saves/{id}/search` finds what the player can
see by name, ranks it, and never reads or returns a hidden value (CLAUDE.md 8; review 10's
paired-state form, M57r-B: vary hidden fields, the JSON stays byte-identical)."""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.integration.test_api_hiring import Client
from tst.api.app import create_app
from tst.api.routers import search as search_router
from tst.config import Settings, get_settings
from tst.db import repository
from tst.loader import LoadedData
from tst.sim.state import GameState

BASE = "/api/saves/s"


@pytest.fixture
def setup(tmp_path: Path, loaded: LoadedData) -> Iterator[tuple[Client, Path]]:
    saves = tmp_path / "saves"
    path = repository.create_save(
        "s", 5, "ex_big_tech_founders", company_name="Searchco", data=loaded, save_dir=saves
    )
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(save_dir=saves)
    with TestClient(app) as client:
        yield Client(client), path


def _state(path: Path) -> GameState:
    with repository.read_session(path) as session:
        return repository.read_state(session)


def test_it_finds_the_players_people_products_and_rivals(setup: tuple[Client, Path]) -> None:
    api, path = setup
    state = _state(path)
    founder = state.person(next(e.person_id for e in state.staff(state.player.id)))
    out = api.get(f"{BASE}/search?q={founder.first_name} {founder.last_name}")
    assert out["results"][0] == {
        "kind": "person",
        "id": founder.id,
        "label": f"{founder.first_name} {founder.last_name}",
        "detail": "Founder",
        "path": f"people/{founder.id}",
    }
    api.post(
        f"{BASE}/products", {"name": "Quokka", "category": "b2b_saas", "segments": ["smb"]}, 201
    )
    found = api.get(f"{BASE}/search?q=quokka")["results"]
    assert [(r["kind"], r["label"]) for r in found] == [("product", "Quokka")]
    assert found[0]["path"] == f"products/{found[0]['id']}"
    rival = next(c for c in state.companies if c.is_rival and c.alive)
    found = api.get(f"{BASE}/search?q={rival.name}")["results"]
    assert found[0]["kind"] == "rival" and found[0]["path"] == f"competitors/{rival.id}"


def test_a_rivals_people_are_not_searchable(setup: tuple[Client, Path]) -> None:
    api, path = setup
    state = _state(path)
    mine = {e.person_id for e in state.staff(state.player.id)}
    theirs = next(
        state.person(e.person_id)
        for c in state.companies
        if c.is_rival
        for e in state.staff(c.id)
        if e.person_id not in mine
    )
    out = api.get(f"{BASE}/search?q={theirs.first_name} {theirs.last_name}")
    assert theirs.id not in {r["id"] for r in out["results"] if r["kind"] == "person"}


def test_every_word_must_match_names_starting_with_it_come_first_and_limit_holds(
    setup: tuple[Client, Path],
) -> None:
    api, _ = setup
    out = api.get(f"{BASE}/search?q=a&limit=5")
    assert out["total"] >= len(out["results"]) and len(out["results"]) <= 5
    starts = [r["label"].lower().startswith("a") for r in out["results"]]
    assert starts == sorted(starts, reverse=True)  # every prefix match before any other
    assert api.get(f"{BASE}/search?q=zzqx nothing")["results"] == []


def test_bad_queries_are_refused(setup: tuple[Client, Path]) -> None:
    api, _ = setup
    api.get(f"{BASE}/search?q=", status=422)
    api.get(f"{BASE}/search?q=a&limit=0", status=422)
    api.get(f"{BASE}/search?q={'x' * 81}", status=422)
    api.get("/api/saves/missing/search?q=a", status=404)


def test_the_ranking_is_stable_and_pure() -> None:
    from tst.api.schemas.search import GlobalSearchResultOut as R

    entries = [
        R(kind="rival", id=3, label="Beta Corp", detail="Rival", path="competitors/3"),
        R(kind="person", id=1, label="Ann Beta", detail="Marketer", path="people/1"),
        R(kind="product", id=2, label="Beta", detail="B2B SaaS", path="products/2"),
    ]
    order = [e.id for e in search_router.search(entries, "beta")]
    assert order == [2, 3, 1]  # prefix matches by kind (product, rival), then the rest
    assert search_router.search(entries, "   ") == []


def _shifted(state: GameState, delta: float) -> GameState:
    """Every hidden value moved: people's potential, hidden traits and true tags; mines' and
    deposits' hidden fields. Shown values (names, roles, places) stay."""
    people = tuple(
        replace(
            p,
            potential_ability=min(200.0, max(10.0, p.potential_ability + 40 * delta)),
            hidden=p.hidden.updated({k: v + 5 * delta for k, v in p.hidden.items}),
            tags=p.tags + (("hidden_test_tag",) if delta else ()),
        )
        for p in state.people
    )
    mines = tuple(
        replace(
            m,
            **{
                f: getattr(m, f) * (1 + delta)
                for f in m.__dataclass_fields__
                if f.startswith("hidden_") and isinstance(getattr(m, f), float)
            },
        )
        for m in state.mines
    )
    return replace(state, people=people, mines=mines)


def test_paired_state_hidden_values_change_nothing_search_returns(
    setup: tuple[Client, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    api, _ = setup
    real = repository.read_state
    queries = ("a", "e", "o", "founder", "rival", "engineer")
    bodies: list[str] = []
    for delta in (0.0, 0.5):

        def read(session: object, _d: float = delta) -> GameState:
            return _shifted(real(session), _d)  # type: ignore[arg-type]

        monkeypatch.setattr(search_router.repository, "read_state", read)
        bodies.append(
            json.dumps([api.get(f"{BASE}/search?q={q}&limit=50") for q in queries], sort_keys=True)
        )
    assert json.loads(bodies[0])[0]["results"], "the queries find something"
    assert bodies[0] == bodies[1]
