"""M71 sub-task 4 (review 12 item 15; playtest 7 bugs 11 and 19, card 8): launch gates and eras.

- Bug 19: "Launch needs quality 30" beside "it can launch once quality reaches 25"; readiness
  read "10 of 25" and "10 of the 30 needed". One threshold now: `launch_needs`, which the launch
  check, the category list and the readiness panel all read.
- Bug 11: every category could be started in any year; the era showed only at launch. A closed
  category now can't be started, and says when it opens.
- Card 8: a mobile line had to be live at home (North America) before it could launch in East
  Asia, where the only spectrum was. A ready line now launches first where its network is."""

from __future__ import annotations

from dataclasses import replace

import pytest

import tst.sim.actions  # noqa: F401  (import order)
from tests.helpers import fresh_game
from tst.api.product_views import categories_out
from tst.balance import m50
from tst.loader import LoadedData
from tst.sim.actions.geo import LaunchInRegion, launch_in_region, launch_problem
from tst.sim.actions.products import CreateProduct, create_product, launch_needs, launch_problems
from tst.sim.calendar import ym_to_turn
from tst.sim.errors import ProductRuleError
from tst.sim.ledger import CASH, USD
from tst.sim.products.models import Product, ProductSegment
from tst.sim.state import GameState, with_product, with_segments
from tst.sim.telecom.models import SpectrumLicence

PLAYER = 1
EAST_ASIA = "east_asia"


def _developing(category: str, pid: int = 9101, quality: float = 10.0) -> Product:
    return Product(
        id=pid,
        company_id=PLAYER,
        category=category,
        name="Gate",
        status="in_development",
        quality=quality,
        feature_points=10_000.0,
        brand=0.0,
        marketing_budget_cents=0,
        created_turn=0,
    )


def test_one_launch_quality_threshold(loaded: LoadedData) -> None:
    state = fresh_game(loaded)
    b, d = loaded.balance, loaded.game_data
    assert b.products.launch_min_quality < 30  # the global floor the dialog used to show (25)
    quality, feature = launch_needs("fintech", b, d)
    assert quality == 30 and feature == b.products.launch_min_feature
    shown = {c.key: c.launch_quality for c in categories_out(state, loaded)}
    assert shown["fintech"] == 30
    assert shown["b2b_saas"] == b.products.launch_min_quality  # no compliance: the floor
    p = _developing("fintech")
    state = with_segments(with_product(state, p), [ProductSegment(p.id, "smb", 5000, 0.0)], [])
    assert "quality 10 of the 30 needed" in launch_problems(state, p, b, d)


def test_a_category_before_its_era_cannot_be_started(loaded: LoadedData) -> None:
    game = m50.start(1, 2000)
    state, b, d = game.state, loaded.balance, loaded.game_data
    cat = d.category("social")  # P11's: Social networks, opened by its era in 2004
    segs = (cat.segment_keys[0],)
    with pytest.raises(ProductRuleError, match=r"^Social networks opens with the .* era \(.*2004"):
        create_product(state, CreateProduct(game.founder_id, "Early", cat.key, segs), b, d)
    out = {c.key: c for c in categories_out(state, loaded)}
    assert out["social"].opens is not None and "2004" in out["social"].opens
    assert out["b2b_saas"].opens is None
    create_product(state, CreateProduct(game.founder_id, "Open", "b2b_saas", ("smb",)), b, d)


def _ready_line(loaded: LoadedData) -> tuple[GameState, Product]:
    state = replace(fresh_game(loaded), turn=ym_to_turn(2020, 1))
    p = replace(_developing("mobile", quality=60.0), name="Nova Mobile")
    state = with_segments(
        with_product(state, p), [ProductSegment(p.id, "telecom_consumer", 4000, 0.0)], []
    )
    return state, p


def test_a_line_launches_first_where_it_holds_spectrum(loaded: LoadedData) -> None:
    b, d = loaded.balance, loaded.game_data
    state, p = _ready_line(loaded)
    assert not launch_problems(state, p, b, d)  # ready
    problem = launch_problem(state, p.id, EAST_ASIA, b, d)
    assert problem == "it must be live at home first, or hold spectrum or a network there"
    lic = SpectrumLicence(1, PLAYER, EAST_ASIA, "korea", "mid", 60.0, 0, 10**9, 0, 400)  # type: ignore[arg-type]
    state = replace(state, telecom=replace(state.telecom, licences=(lic,)))
    assert launch_problem(state, p.id, EAST_ASIA, b, d) is None
    founder = state.founder_of(PLAYER).id  # type: ignore[union-attr]
    out = launch_in_region(
        state,
        LaunchInRegion(founder, p.id, EAST_ASIA),
        b,
        d,
        {(PLAYER, CASH, USD): 10**12},
    )
    launched = out.state.product(p.id)
    assert launched is not None and launched.status == "live"
    assert out.state.product_region(p.id, EAST_ASIA) is not None
    kinds = [item.template for item in out.log]
    assert kinds == ["product_launched", "region_launched"]


def test_other_products_still_launch_at_home_first(loaded: LoadedData) -> None:
    b, d = loaded.balance, loaded.game_data
    state = fresh_game(loaded)
    p = _developing("b2b_saas", quality=60.0)
    state = with_segments(with_product(state, p), [ProductSegment(p.id, "smb", 5000, 0.0)], [])
    assert launch_problem(state, p.id, EAST_ASIA, b, d) == "it must be live at home first"
