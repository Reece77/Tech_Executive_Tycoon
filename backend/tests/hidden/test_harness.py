"""The generic hidden-value harness (M67r-B, review 11 ruling 1): every hidden field, varied
on a played late save, leaves every route, conversation, action and prompt byte-identical.
See `tests/hidden/harness.py`."""

from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Any

import pytest

from tests.hidden import harness as h
from tst.loader import LoadedData
from tst.sim.hidden import HIDDEN, hidden_names


@dataclasses.dataclass(frozen=True, slots=True)
class Base:
    folder: Path
    planted: h.Planted
    shown: dict[str, str]


_BASE: dict[int, Base] = {}


@pytest.fixture(scope="module")
def base(tmp_path_factory: pytest.TempPathFactory, loaded: LoadedData) -> Base:
    """The planted, played save and what it shows (once per worker)."""
    if id(loaded) not in _BASE:
        root = tmp_path_factory.mktemp("hidden")
        folder = root / "base"
        folder.mkdir()
        planted = h.build_base(folder, loaded)
        with h.copy_of(folder, root / "ref") as ref:
            shown = h.shown(ref, loaded, planted)
        _BASE[id(loaded)] = Base(folder, planted, shown)
    return _BASE[id(loaded)]


def _report(base: Base, got: dict[str, str], label: str) -> None:
    diff = h.differences(base.shown, got)
    assert diff == [], f"{label} reaches what is shown: {diff[:20]}"


def test_every_hidden_field_has_an_arm() -> None:
    """Arms come from hidden_names(): a field marked hidden is an arm, or listed in NOT_PLANTED
    with what covers it, and the list names only marked fields."""
    marked = {h._key(c, n) for c, n in h.hidden_fields()}
    armed = {h._key(a.cls, a.field) for a in h.arms()}
    assert marked == armed | set(h.NOT_PLANTED)
    assert not armed & set(h.NOT_PLANTED)
    assert len(armed) >= 40  # people, rivals, media, exploration, conversations, ...


def test_marked_fields_are_sim_cores() -> None:
    """`field(metadata=HIDDEN)` is sim-core's marker: hidden_names() reads it."""

    @dataclasses.dataclass(frozen=True)
    class X:
        a: int = dataclasses.field(metadata=HIDDEN)
        b: int = 0

    assert hidden_names(X) == {"a"}


@pytest.mark.parametrize("arm", h.arms(), ids=lambda a: a.id)
def test_a_hidden_field_changes_nothing_shown(
    arm: h.Arm, base: Base, loaded: LoadedData, tmp_path: Path
) -> None:
    with h.copy_of(base.folder, tmp_path / "arm") as folder:
        assert h.varied(folder, arm, base.planted, loaded), (
            f"the save has no {arm.id} to vary: plant one, or list it in NOT_PLANTED"
        )
        got = h.shown(folder, loaded, base.planted)
    _report(base, got, arm.id)


@pytest.mark.parametrize("name", sorted(h.ENTITY_ARMS))
def test_a_hidden_record_changes_nothing_shown(
    name: str, base: Base, loaded: LoadedData, tmp_path: Path
) -> None:
    with h.copy_of(base.folder, tmp_path / "arm") as folder:
        h.write_variant(folder, lambda s: h.ENTITY_ARMS[name](s, base.planted))
        got = h.shown(folder, loaded, base.planted)
    _report(base, got, name)


def test_a_planted_leak_fails_the_harness(
    base: Base, loaded: LoadedData, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A route that shows a hidden value (a person's potential) is caught by its arm."""
    real = h.create_app

    def leaky() -> Any:
        app = real()

        @app.get("/api/saves/{save_id}/planted-leak")
        def leak(save_id: str) -> dict[str, float]:
            folder = tmp_path / "arm"
            state, _ = h.read_state(folder)
            return {"x": state.person(base.planted.a).potential_ability}

        return app

    monkeypatch.setattr(h, "create_app", leaky)
    arm = next(a for a in h.arms() if a.id == "Person.potential_ability")
    with h.copy_of(base.folder, tmp_path / "arm") as folder:
        before = h.crawl_only(folder, base.planted)
        assert h.varied(folder, arm, loaded=loaded, planted=base.planted)
        after = h.crawl_only(folder, base.planted)
    assert h.differences(before, after) == ["GET /api/saves/h/planted-leak"]


@pytest.mark.parametrize("leak", ["Report.bias_pa", "rival shortlists"])
def test_a_planted_talent_leak_fails_the_harness(
    leak: str, base: Base, loaded: LoadedData, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M70 (69.9): a route that shows a scout's bias, or which rivals shortlisted the player's
    prospects, is caught by the new field's arm or the shortlists' entity arm."""
    real = h.create_app

    def leaky() -> Any:
        app = real()

        @app.get("/api/saves/{save_id}/planted-leak")
        def planted_leak(save_id: str) -> dict[str, object]:
            state, _ = h.read_state(tmp_path / "arm")
            t = state.talent
            return {"bias": [r.bias_pa for r in t.reports], "rivals": len(t.shortlists)}

        return app

    monkeypatch.setattr(h, "create_app", leaky)
    with h.copy_of(base.folder, tmp_path / "arm") as folder:
        before = h.crawl_only(folder, base.planted)
        if leak in h.ENTITY_ARMS:
            h.write_variant(folder, lambda s: h.ENTITY_ARMS[leak](s, base.planted))
        else:
            arm = next(a for a in h.arms() if a.id == leak)
            assert h.varied(folder, arm, loaded=loaded, planted=base.planted)
        after = h.crawl_only(folder, base.planted)
    assert h.differences(before, after) == ["GET /api/saves/h/planted-leak"]
