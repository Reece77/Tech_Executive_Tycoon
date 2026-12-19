"""Review 12: a route that shows a hidden value ROUNDED (as a shown number would be) is not
caught by the harness's arm, whose step is 0.1% of the value. Copy into tests/hidden/ to run."""
from __future__ import annotations
from pathlib import Path
from typing import Any
import pytest
from tests.hidden import harness as h
from tests.hidden.test_harness import Base, base  # noqa: F401  (the module fixture)
from tst.loader import LoadedData


@pytest.mark.parametrize("how", ["exact", "round", "relation_band"])
def test_rounded_leak(how: str, base: Base, loaded: LoadedData, tmp_path: Path,
                      monkeypatch: pytest.MonkeyPatch) -> None:
    real = h.create_app

    def leaky() -> Any:
        app = real()

        @app.get("/api/saves/{save_id}/planted-leak")
        def leak(save_id: str) -> dict[str, float]:
            state, _ = h.read_state(tmp_path / "arm")
            pa = state.person(base.planted.a).potential_ability
            rel = next(r.score for r in state.rival_strategy.relations
                       if base.planted.dell in (r.a_id, r.b_id))
            return {"exact": {"x": pa}, "round": {"x": round(pa)},
                    "relation_band": {"x": "hostile" if rel < -30 else "cool"}}[how]

        return app

    monkeypatch.setattr(h, "create_app", leaky)
    arm_id = "Relation.score" if how == "relation_band" else "Person.potential_ability"
    arm = next(a for a in h.arms() if a.id == arm_id)
    with h.copy_of(base.folder, tmp_path / "arm") as folder:
        before = h.crawl_only(folder, base.planted)
        assert h.varied(folder, arm, loaded=loaded, planted=base.planted)
        after = h.crawl_only(folder, base.planted)
    print(how, before["GET /api/saves/h/planted-leak"], after["GET /api/saves/h/planted-leak"])
    assert h.differences(before, after) == ["GET /api/saves/h/planted-leak"], f"{how}: leak not caught"
