"""M66 (review 11 #13): search and the palette link only to screens that open what they find.

A subsidiary's or a retired product is not offered (Products' detail refuses both: `own_product`),
and every facility kind links to the screen on the map that lists it, never to Cloud by default."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.integration.test_api_hiring import Client
from tst.api.app import create_app
from tst.api.routers import onboarding
from tst.config import Settings, get_settings
from tst.db import repository
from tst.loader import LoadedData
from tst.sim.state import GameState

BASE = "/api/saves/s"
# The map's destination paths a facility may link to (frontend/src/lib/nav.ts).
SCREENS = {
    "cloud",
    "hardware",
    "resources/refineries",
    "resources/mines",
    "chips/fabs",
    "vehicles/cars",
    "vehicles/mobility",
    "space",
    "telecom",
    "power",
    "recruitment/training",  # M70: the Training tab lists training centres
}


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


def test_every_facility_kind_links_to_the_screen_that_lists_it(loaded: LoadedData) -> None:
    kinds = set(loaded.balance.facility.kinds)
    assert set(onboarding.FACILITY_SCREENS) == kinds
    assert set(onboarding.FACILITY_SCREENS.values()) <= SCREENS


def test_retired_and_subsidiary_products_are_not_offered(
    setup: tuple[Client, Path], loaded: LoadedData, monkeypatch: pytest.MonkeyPatch
) -> None:
    api, path = setup
    for name in ("Kept", "Gone", "Theirs"):
        api.post(
            f"{BASE}/products", {"name": name, "category": "b2b_saas", "segments": ["smb"]}, 201
        )
    state = _state(path)
    me = state.player.id
    sub = me + 10_000  # a group member that is not the player
    by_name = {p.name: p for p in state.products}
    products = tuple(
        replace(p, status="retired")
        if p.name == "Gone"
        else replace(p, company_id=sub)
        if p.name == "Theirs"
        else p
        for p in state.products
    )
    monkeypatch.setattr(onboarding.unlocks, "group_ids", lambda _s: {me, sub})
    shown = {
        e.label
        for e in onboarding.palette(replace(state, products=products), loaded)
        if e.kind == "product"
    }
    assert "Kept" in shown
    assert "Gone" not in shown and "Theirs" not in shown
    assert by_name["Kept"].company_id == me
