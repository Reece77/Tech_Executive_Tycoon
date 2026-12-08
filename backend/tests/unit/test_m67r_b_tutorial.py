"""M67r-B (review 11 item 19): tutorial chapter 5's `acquired` and `integrated` steps count only
an acquisition agreed in a negotiation (the mode's `talked_targets`), which stays out of the
state's equality (so the M30 digest is unchanged)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from tests.helpers import fresh_game
from tst.loader import load_all
from tst.sim.mna.models import Acquisition
from tst.sim.modes import tutorial
from tst.sim.modes.models import GameMode
from tst.sim.state import GameState

LOADED = load_all(Path(__file__).resolve().parents[2] / "data")
KEY = "first_acquisition"


def _state(talked: tuple[int, ...]) -> GameState:
    state = fresh_game(LOADED)
    bought = Acquisition(
        deal_id=1,
        acquirer_id=state.player.id,
        target_id=99,
        mode="integrate",
        closed_turn=state.turn,
        price_cents=1,
    )
    mode = GameMode(kind="scenario", scenario=f"tutorial/{KEY}", talked_targets=talked)
    return replace(state, acquisitions=(bought,), mode=mode)


def test_only_an_acquisition_agreed_in_talks_ticks_the_chapter() -> None:
    ch = tutorial.chapter(LOADED.game_data, KEY)
    for talked, want in (((), False), ((99,), True), ((7,), False)):
        state = _state(talked)
        ticks = [tutorial.step_done(s, ch, state, state.turn, LOADED.balance) for s in ch.steps]
        assert ticks == [want, want], talked


def test_the_record_is_left_out_of_the_modes_equality() -> None:
    a = GameMode(kind="scenario", talked_targets=())
    b = GameMode(kind="scenario", talked_targets=(3,))
    assert a == b and b.talked_targets == (3,)
