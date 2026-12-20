"""M71 sub-task 3 (playtest 7, card 1): chapter 3's rival acts visibly.

Playtest 7: "Chapter 3 is too easy: won in 8 months, and the rival never visibly acted." The
cut was a price set once at the start; nothing in the news named it, and 67.2's repositioning
stepped the rival's price back toward its target every month. Reproduced before the fix: no
move and no price war at the start, and the rival's price rose within months."""

from __future__ import annotations

import tst.sim.actions  # noqa: F401  (import order: what_next's fx imports actions)
from tst.balance import m65
from tst.loader import LoadedData
from tst.sim.modes import tutorial
from tst.sim.modes.scenarios import deadline_turn
from tst.sim.rivals.strategy.ledger import in_war


def test_chapter_three_opens_with_a_price_war_in_the_news(loaded: LoadedData) -> None:
    state = m65.start_chapter(loaded, "rival_war", 7).state
    ch = tutorial.chapter(loaded.game_data, "rival_war")
    rival = tutorial.rival_of(state, loaded.game_data)
    assert rival is not None
    company = state.company(rival.company_id)
    moves = [m for m in state.rival_moves if m.turn == state.turn and m.company_id == company.id]
    assert [m.action for m in moves] == ["price_cut"]
    assert moves[0].detail.startswith(f"{company.name} cut {rival.name}'s prices to 50% of")
    assert "Brightdesk" in moves[0].detail
    wars = [w for w in state.rival_strategy.wars if w.product_id == rival.id]
    assert wars and all(w.target_id == state.player.id for w in wars)
    assert all(w.end_turn == deadline_turn(ch) for w in wars)
    for seg in state.segments_of(rival.id):
        if seg.segment in ch.products[0].segments:
            assert in_war(state, rival.id, seg.segment)


def test_the_rival_holds_its_cut_while_the_war_runs(loaded: LoadedData) -> None:
    game = m65.start_chapter(loaded, "rival_war", 7)
    start = game.state
    rival = tutorial.rival_of(start, loaded.game_data)
    assert rival is not None
    before = {s.segment: s.price_cents for s in start.segments_of(rival.id)}
    for _ in range(6):
        game.turn()
    after = {s.segment: s.price_cents for s in game.state.segments_of(rival.id)}
    shared = [
        k
        for k in before
        if k in tutorial.chapter(loaded.game_data, "rival_war").products[0].segments
    ]
    assert shared
    for k in shared:
        assert (after[k] or 0) <= (before[k] or 0), (k, before[k], after[k])
