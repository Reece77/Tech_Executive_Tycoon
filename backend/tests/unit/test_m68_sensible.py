"""M68 (`tst.balance.sensible.store_removals`): an app a store has removed is complied with the
month it shows as removed, from the Platforms screen, without waiting for the removal's critical
event (which can queue behind other critical events, M46's slot); nothing else is touched."""

from __future__ import annotations

from tests.platform_helpers import platform_state
from tst.balance import sensible
from tst.balance.game import Game, start_game
from tst.loader import LoadedData
from tst.sim.platforms import gatekeep
from tst.sim.platforms.models import PlatformListing
from tst.sim.products.models import Product, ProductSegment
from tst.sim.state import with_product, with_product_segment

APP_ID = 990_001


def _game_with_removed_app(loaded: LoadedData) -> tuple[Game, int]:
    game = start_game(loaded, 1)
    state, _ = platform_state(loaded)
    app = Product(
        id=APP_ID,
        company_id=state.player.id,
        category="consumer_apps",
        name="Test App",
        status="live",
        quality=60.0,
        feature_points=100.0,
        brand=40.0,
        marketing_budget_cents=0,
        created_turn=state.turn - 12,
        launched_turn=state.turn - 6,
    )
    state = with_product_segment(
        with_product(state, app), ProductSegment(APP_ID, "consumer", 40, 1_000_000.0)
    )
    store = next(p for p in state.platforms if p.kind == "device")
    rows = (
        PlatformListing(APP_ID, store.id, "north_america", "removed", state.turn),
        PlatformListing(APP_ID, store.id, "europe", "removed", state.turn),
    )
    game.state = state.evolve(platform_listings=rows)
    return game, store.id


def test_a_removed_app_is_complied_with_at_once(loaded: LoadedData) -> None:
    game, _ = _game_with_removed_app(loaded)
    assert gatekeep.removed_of(game.state, APP_ID)
    sensible.store_removals(game)
    state = game.state
    assert not gatekeep.removed_of(state, APP_ID)
    assert {x.status for x in state.platform_listings if x.product_id == APP_ID} == {"listed"}


def test_nothing_removed_nothing_done(loaded: LoadedData) -> None:
    game, _ = _game_with_removed_app(loaded)
    game.state = game.state.evolve(platform_listings=())
    before = game.state
    sensible.store_removals(game)
    assert game.state == before
