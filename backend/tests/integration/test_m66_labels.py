"""M66 sub-task 4 (docs/ui/audit.md finding 7): the API sends display labels next to the raw
keys screens showed (regions, countries, autonomy levels, the pharma plant build's options),
each read from the game data the engine uses, so no screen needs a key or a local label map."""

from __future__ import annotations

from pathlib import Path

from tests.integration.test_m38_vehicles_api import _save as _car_save
from tests.integration.test_m40_space_api import _save as _space_save
from tests.integration.test_m42_pharma_api import _save as _pharma_save
from tst.api.labels import country_label, humanize, region_label, region_labels
from tst.api.pharma_views import pharma_out
from tst.api.space_views import space_out
from tst.api.vehicle_views import level_label, vehicles_out
from tst.db.repository import open_session
from tst.db.state_io import load_state
from tst.loader import LoadedData
from tst.sim.state import GameState


def _state(path: Path) -> GameState:
    with open_session(path) as session:
        return load_state(session)


def _is_label(text: str) -> bool:
    return bool(text) and "_" not in text


def test_region_and_country_labels_come_from_the_data(loaded: LoadedData) -> None:
    d = loaded.game_data
    for r in d.regions:
        assert region_label(d, r.key) == r.label
    assert region_labels(d, ["north_america", "east_asia"]) == ["North America", "East Asia"]
    assert d.countries is not None
    for c in d.countries.countries:
        assert country_label(d, c.key) == c.label
    assert country_label(d, "china") == "China"  # the country, not the bloc
    assert country_label(d, "us_aligned") == "the US-aligned bloc"
    assert humanize("south_korea") == "South korea"  # the last resort only


def test_vehicles_send_country_region_and_level_labels(tmp_path: Path, loaded: LoadedData) -> None:
    path, _ = _car_save(tmp_path, loaded)
    v = vehicles_out(_state(path), loaded)
    b, d = loaded.balance, loaded.game_data
    assert v.battery.cell_makers
    for m in v.battery.cell_makers:
        assert m.country_label == country_label(d, m.country)
        assert _is_label(m.country_label)
    assert next(m for m in v.battery.cell_makers if m.key == "catl").country_label == "China"
    for r in v.regions:
        assert r.approved_level_labels == [level_label(b, k) for k in r.approved_levels]
        for s in r.subsidies:
            assert _is_label(s.country_label)
        for t in r.tariffs:
            assert _is_label(t.origin_label) and _is_label(t.market_label)
    for k, lv in b.vehicles.levels.items():
        assert level_label(b, k) == lv.label
    assert v.cars
    car = v.cars[0]
    assert car.level_label == level_label(b, car.level)
    assert car.capable_level_label == level_label(b, car.capable_level)
    assert car.spec.autonomy_label == level_label(b, car.spec.autonomy)
    makers = {m.key: m.name for m in v.battery.cell_makers}
    assert car.spec.cells_label == makers.get(car.spec.cells, "Your own cell plants")
    assert [o.key for o in v.options.cell_source_options] == v.options.cell_sources
    for o in v.options.cell_source_options:
        if o.key in makers:
            assert o.label.startswith(makers[o.key] + " (") and _is_label(o.label)
        else:
            assert o.label == "Your own cell plants"
    for lr in car.levels:
        assert lr.region_label == d.region(lr.region).label
        assert lr.level_label == level_label(b, lr.level)
        assert lr.approved_labels == [level_label(b, k) for k in lr.approved]
    for e in car.eligibility:
        assert e.region_label == d.region(e.region).label
    for rival in v.rivals:
        for sh in rival.shares:
            assert sh.region_label == d.region(sh.region).label


def test_pharma_sends_the_plant_build_options(tmp_path: Path, loaded: LoadedData) -> None:
    path = _pharma_save(tmp_path, loaded)
    out = pharma_out(_state(path), loaded)
    d = loaded.game_data
    assert d.pharma is not None
    assert [(k.key, k.label) for k in out.plant_kinds] == [
        (p.kind, p.label) for p in d.pharma.plants
    ]
    assert [r.key for r in out.plant_regions] == d.region_keys
    assert [r.label for r in out.plant_regions] == [r.label for r in d.regions]
    assert all(_is_label(r.label) for r in out.plant_regions)


def test_space_sends_launch_site_region_labels(tmp_path: Path, loaded: LoadedData) -> None:
    path, _, _ = _space_save(tmp_path, loaded)
    out = space_out(_state(path), loaded)
    d = loaded.game_data
    assert out.site_regions
    assert out.site_region_labels == [d.region(r).label for r in out.site_regions]
    for c in out.constellations:
        assert c.covered_labels == [d.region(r).label for r in c.covered]
        for sh in c.shells:
            assert sh.region_labels == [d.region(r).label for r in sh.regions]
