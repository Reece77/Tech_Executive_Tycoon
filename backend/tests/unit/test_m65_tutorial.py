"""M65: the tutorial's chapters on fixtures. Each chapter's start (as New game builds it) has
nothing done and no verdict; chapter 3's scripted rival undercuts the player; the coach names
the first step not done; chapter 1 is won by the sensible script and lost by the passive one
on a seed. The 10-seed table is nightly (tests/balance/test_m65_balance.py)."""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from simcore.kernel.money import times

from tst.balance import m65
from tst.loader import LoadedData
from tst.sim import unlocks
from tst.sim.modes import tutorial
from tst.sim.modes.tutorial import StepState
from tst.sim.state import GameState


def test_five_chapters_with_known_screens(loaded: LoadedData) -> None:
    data = loaded.game_data
    assert [c.key for c in data.tutorial] == [f"tutorial/{k}" for k in m65.CHAPTERS]
    for ch in data.tutorial:
        assert ch.goal.kind == "tutorial" and ch.steps
        for s in ch.steps:
            assert s.screen in unlocks.BY_KEY, (ch.key, s.key, s.screen)
    # chapters are not scenarios on the Scenarios screen
    assert not any(tutorial.is_tutorial_key(h.key) for h in data.historical)
    assert data.tutorial_graduate is not None


@pytest.mark.parametrize("key", [k for k in m65.CHAPTERS if k != "rival_war"])
def test_each_start_is_open(key: str, loaded: LoadedData) -> None:
    _open_start(m65.start_chapter(loaded, key, 1).state, key, loaded)


def _open_start(state: GameState, key: str, loaded: LoadedData) -> None:
    got = tutorial.steps(state, loaded.balance, loaded.game_data)
    assert got is not None
    ch, ticks = got
    assert ch.key == f"tutorial/{key}"
    assert not all(t.done for t in ticks), key
    assert state.mode is not None and state.mode.result is None


def test_the_rival_war_start_undercuts_the_player(loaded: LoadedData) -> None:
    """apply_start draws nothing: the rival and its prices follow from the seeded world."""
    a = m65.start_chapter(loaded, "rival_war", 7).state
    _open_start(a, "rival_war", loaded)
    ra = tutorial.rival_of(a, loaded.game_data)
    assert ra is not None
    assert tutorial.apply_start(a, "rival_war", loaded.game_data, loaded.balance).segments_of(
        ra.id
    ) == (
        a.segments_of(ra.id)
    )  # applying it again changes nothing: the start is a function of the state
    ch = tutorial.chapter(loaded.game_data, "rival_war")
    assert ch.undercut is not None
    spec = ch.products[0]
    for seg in a.segments_of(ra.id):
        mine = spec.segments.get(seg.segment)
        if mine is not None:
            assert seg.price_cents == times(round(mine.price_dollars * 100), ch.undercut.share)


@settings(max_examples=40, deadline=None)
@given(mask=st.lists(st.booleans(), min_size=3, max_size=3))
def test_coach_names_the_first_step_not_done(mask: list[bool], loaded: LoadedData) -> None:
    ch = tutorial.chapter(loaded.game_data, "found_and_ship")
    ticks = tuple(StepState(s, d) for s, d in zip(ch.steps, mask, strict=True))
    line = tutorial.coach_line(ch, ticks)
    if all(mask):
        assert "Every step is done" in line
    else:
        assert line == ch.steps[mask.index(False)].hint


def test_chapter_one_is_won_by_playing_and_lost_by_waiting(loaded: LoadedData) -> None:
    won = m65.run_one(loaded, "found_and_ship", 1, "sensible")
    assert won.result == "success", won
    lost = m65.run_one(loaded, "found_and_ship", 1, "passive")
    assert lost.result == "failure", lost
