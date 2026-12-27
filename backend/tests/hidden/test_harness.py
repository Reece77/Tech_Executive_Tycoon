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
    month: dict[str, str]  # the unvaried save after one more month, numbers masked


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
            month = h.played(ref, loaded, planted)
        _BASE[id(loaded)] = Base(folder, planted, shown, month)
    return _BASE[id(loaded)]


def _report(base: Base, got: dict[str, str], label: str) -> None:
    diff = h.differences(base.shown, got)
    assert diff == [], f"{label} reaches what is shown: {diff[:20]}"


def _report_month(base: Base, got: dict[str, str], label: str) -> None:
    if label in h.OUTCOMES:
        assert h.differences(base.month, got), f"{label}: listed in OUTCOMES but changes nothing"
        return
    diff = h.differences(base.month, got)
    assert diff == [], f"{label} reaches what the next month shows: {diff[:20]}"


def test_every_hidden_field_has_an_arm() -> None:
    """Arms come from hidden_names(): a field marked hidden is an arm, listed in NOT_PLANTED
    with what covers it (never stored: at most MAX_NOT_PLANTED), or a talk's public input; the
    lists name only marked fields (review 12 ruling 2: every marked field planted)."""
    marked = {h._key(c, n) for c, n in h.hidden_fields()}
    armed = {h._key(a.cls, a.field) for a in h.arms()}
    excused = set(h.NOT_PLANTED) | set(h.PUBLIC_INPUTS)
    assert marked == armed | excused
    assert not armed & excused
    assert not set(h.NOT_PLANTED) & set(h.PUBLIC_INPUTS)
    assert len(h.NOT_PLANTED) <= h.MAX_NOT_PLANTED
    assert len(armed) >= 80  # people, rivals, M&A, listing, mines, pharma, medical, ...


def test_every_route_answers(base: Base) -> None:
    """R12-07: every save GET route is reached with its path parameters filled (route_urls
    fails on one it cannot fill) and answers 200, unless NOT_OK says why not."""
    routes = {k: v for k, v in base.shown.items() if k.startswith("GET ")}
    not_ok = {k for k, v in routes.items() if not v.startswith("200 ")}
    assert not_ok == set(h.NOT_OK), {k: routes[k][:120] for k in not_ok ^ set(h.NOT_OK)}
    assert len(routes) >= 170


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
        month = h.played(folder, loaded, base.planted)
    _report(base, got, arm.id)
    _report_month(base, month, arm.id)


@pytest.mark.parametrize("name", sorted(h.ENTITY_ARMS))
def test_a_hidden_record_changes_nothing_shown(
    name: str, base: Base, loaded: LoadedData, tmp_path: Path
) -> None:
    with h.copy_of(base.folder, tmp_path / "arm") as folder:
        h.write_variant(folder, lambda s: h.ENTITY_ARMS[name](s, base.planted))
        got = h.shown(folder, loaded, base.planted)
        month = h.played(folder, loaded, base.planted)
    _report(base, got, name)
    _report_month(base, month, name)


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


@pytest.mark.parametrize("leak", ["BoardYear.leniency", "BoardRequest.firmness"])
def test_a_planted_board_leak_fails_the_harness(
    leak: str, base: Base, loaded: LoadedData, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M77 (71.6): a route that shows how far under its line a board would still say yes, or
    how good an answer a request takes, is caught by the new field's arm."""
    real = h.create_app

    def leaky() -> Any:
        app = real()

        @app.get("/api/saves/{save_id}/planted-leak")
        def planted_leak(save_id: str) -> dict[str, object]:
            state, _ = h.read_state(tmp_path / "arm")
            room = state.board_room
            return {
                "leniency": [y.leniency for y in room.years],
                "firmness": [r.firmness for r in room.requests],
            }

        return app

    monkeypatch.setattr(h, "create_app", leaky)
    arm = next(a for a in h.arms() if a.id == leak)
    with h.copy_of(base.folder, tmp_path / "arm") as folder:
        before = h.crawl_only(folder, base.planted)
        assert h.varied(folder, arm, loaded=loaded, planted=base.planted)
        after = h.crawl_only(folder, base.planted)
    assert h.differences(before, after) == ["GET /api/saves/h/planted-leak"]


# --- One planted leak per surface (review 12 ruling 2) -----------------------------------------
# Each patches the game's code behind one surface to say whether the planted person's potential
# moved (words, so the month's number mask keeps them), varies Person.potential_ability, and
# asserts that surface alone sees it.


def _moved(folder: Path, planted: h.Planted, base_pa: float) -> str:
    state, _ = h.read_state(folder)
    return "moved" if state.person(planted.a).potential_ability != base_pa else "same"


def _leak(
    surface: str, folder: Path, planted: h.Planted, base_pa: float, mp: pytest.MonkeyPatch
) -> None:
    if surface == "conversations":
        from tst.api.routers import negotiations

        real_out = negotiations.negotiation_out

        label = _moved(folder, planted, base_pa)  # read once: the talks move the save aside

        def out(conv: Any) -> Any:
            return real_out(conv).model_copy(update={"subject": label})

        mp.setattr(negotiations, "negotiation_out", out)
    elif surface == "actions":
        from tst.sim import actions
        from tst.sim.errors import GameOverError

        def refuse(state: Any, _balance: Any) -> None:
            pa = state.person(planted.a).potential_ability
            raise GameOverError("moved" if pa != base_pa else "same")

        mp.setattr(actions, "check_can_play", refuse)
    elif surface == "prompts":
        from tst.events import context

        real_facts = context.facts

        def facts(state: Any, event: Any, data: Any) -> list[str]:
            pa = state.person(planted.a).potential_ability
            return [*real_facts(state, event, data), "moved" if pa != base_pa else "same"]

        mp.setattr(context, "facts", facts)
    elif surface == "cli":
        import tst.cli

        real_money = tst.cli.format_money
        moved = _moved(folder, planted, base_pa)
        mp.setattr(tst.cli, "format_money", lambda c: f"{real_money(c)} {moved}")
    elif surface == "month":
        from tst.sim.people import reasons

        real_key = reasons.public_key

        def key(state: Any, pid: int, k: str) -> str:
            pa = state.person(planted.a).potential_ability
            out = real_key(state, pid, k)
            return f"{out}_moved" if pid == planted.a and pa != base_pa else out

        mp.setattr(reasons, "public_key", key)


def _surface(surface: str, folder: Path, loaded: LoadedData, planted: h.Planted) -> dict[str, str]:
    from tests.hidden import surfaces

    if surface == "month":
        return h.played(folder, loaded, planted)
    state, balances = h.read_state(folder)
    if surface == "conversations":
        return surfaces.conversations(folder, state, planted, "template")
    if surface == "actions":
        return surfaces.actions(state, balances, loaded, planted)
    if surface == "cli":
        return surfaces.cli(folder, state, planted)
    with h.restored(folder):
        return surfaces.prompts(folder, loaded)


PREFIX: dict[str, str | tuple[str, ...]] = {
    "conversations": "talk ",
    "actions": "action ",
    "prompts": ("prompt ", "events written"),
    "cli": "cli ",
    "month": "",
}


@pytest.mark.parametrize("surface", sorted(PREFIX))
def test_a_planted_leak_on_each_surface_fails_the_harness(
    surface: str, base: Base, loaded: LoadedData, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    arm = next(a for a in h.arms() if a.id == "Person.potential_ability")
    state, _ = h.read_state(base.folder)
    base_pa = state.person(base.planted.a).potential_ability
    with h.copy_of(base.folder, tmp_path / "before") as folder:
        _leak(surface, folder, base.planted, base_pa, monkeypatch)
        before = _surface(surface, folder, loaded, base.planted)
    monkeypatch.undo()
    with h.copy_of(base.folder, tmp_path / "after") as folder:
        assert h.varied(folder, arm, base.planted, loaded)
        _leak(surface, folder, base.planted, base_pa, monkeypatch)
        after = _surface(surface, folder, loaded, base.planted)
    diff = h.differences(before, after)
    assert diff, f"a planted {surface} leak went unseen"
    assert all(k.startswith(PREFIX[surface]) for k in diff), diff[:5]
