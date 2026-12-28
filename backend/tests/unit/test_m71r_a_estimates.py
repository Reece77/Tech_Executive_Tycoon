"""M71r-A sub-task 1 (review 12 ruling 4): leaks the full harness found, each reproduced on its
own. An acquisition talk opens from what the player was told, never the target file's hidden
board bar or exact counter; a unit's chemistry as the API estimates it reads the relationship
labels, never the true values."""

from __future__ import annotations

from dataclasses import replace

from tests.helpers import make_person, with_employee
from tst.balance import m22
from tst.balance.game import Game, start_game
from tst.sim.calendar import ym_to_turn
from tst.sim.ledger import CASH, USD
from tst.sim.mna import formulas as mf
from tst.sim.mna import valuation
from tst.sim.mna.models import TargetFile
from tst.sim.negotiation import deals
from tst.sim.people.mentoring import chemistry_factors
from tst.sim.people.relationships import Relationship, relationship_label
from tst.sim.rng import RngFactory
from tst.sim.state import GameState, with_relationship

RICH = 10**13


def _game() -> Game:
    g = start_game(m22.loaded(), 3)
    g.state = replace(g.state, turn=ym_to_turn(2027, 1))
    g.balances[(1, CASH, USD)] = g.balances.get((1, CASH, USD), 0) + RICH
    return g


def _with_file(state: GameState, file: TargetFile) -> GameState:
    kept = tuple(
        f
        for f in state.target_files
        if (f.acquirer_id, f.target_id) != (file.acquirer_id, file.target_id)
    )
    return state.evolve(target_files=(*kept, file))


def _talk(g: Game, state: GameState, target: int) -> deals.Deal:
    lg = m22.loaded()
    return deals.deal_for(
        state, "acquisition", {"target_id": target}, RngFactory(3), g.balances,
        lg.balance, lg.game_data,
    )  # fmt: skip


def test_a_listed_targets_talk_opens_from_the_median_bar() -> None:
    """Two target files differing only in the hidden board bar: the talk's public zone and
    medians are the same, and sit at the median bar. Before the fix a public target opened
    at $14B from a bar of 1.35 where the median gave $10.4B (the harness's TargetFile arm)."""
    lg = m22.loaded()
    g = _game()
    target = next(
        c.id
        for c in sorted(g.state.rivals(), key=lambda c: c.id)
        if valuation.is_listed(g.state, c.id, lg.game_data)
    )
    player = g.state.player.id
    talks = [
        _talk(g, _with_file(g.state, TargetFile(player, target, board_bar=bar)), target)
        for bar in (0.10, 1.35)
    ]
    assert talks[0].ref.public_zones == talks[1].ref.public_zones
    assert talks[0].ref.public_medians == talks[1].ref.public_medians
    assert talks[0].ref.zones != talks[1].ref.zones  # the true bars still differ
    cap = valuation.market_cap_cents(g.state, target, g.balances, lg.balance, lg.game_data)
    assert cap
    median = -(-cap * (1 + mf.board_bar(0.0, lg.balance.mna)) // 1)
    zones = talks[0].ref.public_zones
    assert zones is not None
    assert abs(zones[0][1] - median) <= 1


def test_a_private_targets_talk_opens_from_the_counter_said() -> None:
    """Two files whose shown counter is the same and whose exact counters differ: the public
    zone is the same, and opens at the counter as it was said."""
    lg = m22.loaded()
    g = _game()
    target = next(
        c.id
        for c in sorted(g.state.rivals(), key=lambda c: c.id)
        if not valuation.is_listed(g.state, c.id, lg.game_data)
    )
    player = g.state.player.id
    exact = 412_345_678_901
    said = mf.shown_counter(exact)
    talks = [
        _talk(
            g,
            _with_file(
                g.state,
                TargetFile(player, target, counter_cents=said, counter_exact=e, rounds=1),
            ),
            target,
        )
        for e in (exact, exact + (said - exact) // 2 + 1)
    ]
    assert mf.shown_counter(exact + (said - exact) // 2 + 1) == said
    zones = talks[0].ref.public_zones
    assert zones is not None  # before the fix: none, so the talk opened from the exact counter
    assert zones[0][0] == max(said, zones[0][1])
    assert talks[0].ref.public_zones == talks[1].ref.public_zones
    assert talks[0].ref.public_medians == talks[1].ref.public_medians


def _unit_pair(value: float) -> tuple[GameState, int]:
    lg = m22.loaded()
    g = _game()
    state = g.state
    ids = []
    for level in ("mid", "senior"):
        pid, nxt = state.next_ids.take("person")
        state = replace(state, next_ids=nxt)
        state = with_employee(lg, state, make_person(lg, pid, level=level), 10_000_000)
        ids.append(pid)
    a, b = sorted(ids)
    state = with_relationship(state, Relationship(a, b, value, value, state.turn - 24))
    return state, state.player.id


def test_shown_chemistry_reads_the_relationship_label() -> None:
    """Two true values with the same label give the same shown chemistry, and different true
    chemistry (the API's team estimate used the true one before the fix)."""
    lg = m22.loaded()
    rb = lg.balance.relationships
    values = (21.0, 28.0)  # both "good", and both under `chemistry.span` (30 from M77)
    assert relationship_label(values[0], rb) == relationship_label(values[1], rb)
    shown, true = [], []
    for v in values:
        state, cid = _unit_pair(v)
        shown.append(dict(chemistry_factors(state, cid, lg.balance, shown=True)))
        true.append(dict(chemistry_factors(state, cid, lg.balance)))
    assert shown[0] == shown[1]
    assert true[0] != true[1]
