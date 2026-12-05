"""M62 sub-task 6 (docs/formulas.md 67.6; review 10's standard): two states that differ only
in a rival's true strategy, its switch record or a relation score give byte-identical API JSON
and prompts. The guess reads observed moves and prices only; the stance reads observed events."""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from tests.helpers import fresh_game
from tst.api.intelligence_views import intelligence_out
from tst.api.rival_views import news_months, rival_profile, rivals_out
from tst.events.service import fallback_text, text_prompt
from tst.loader import LoadedData
from tst.sim.rivals.models import RivalMove
from tst.sim.rivals.strategy.models import Relation, RelationEvent, RivalStrategy, StrategyState
from tst.sim.state import CompanyState, GameState

JAN_2027 = 204


def _co(state: GameState, name: str) -> CompanyState:
    return next(c for c in state.companies if c.name == name)


def _base(loaded: LoadedData) -> GameState:
    """A 2027 world in which Dell made observed moves and bid for the player once."""
    state = fresh_game(loaded).evolve(turn=JAN_2027 + 5)
    dell = _co(state, "Dell")
    moves = tuple(
        RivalMove(
            id=900_000 + i,
            company_id=dell.id,
            turn=state.turn - i,
            action=action,
            detail=f"Dell {action.replace('_', ' ')}",
        )
        for i, action in enumerate(
            ["price_cut", "price_cut", "cut_costs", "price_war", "quality_push"]
        )
    )
    event = RelationEvent(state.turn - 2, dell.id, state.player.id, "hostile_bid")
    return state.evolve(
        rival_moves=(*state.rival_moves, *moves),
        rival_strategy=StrategyState(events=(event,)),
    )


def _variants(loaded: LoadedData) -> list[GameState]:
    base = _base(loaded)
    dell, player = _co(base, "Dell").id, base.player.id
    st = base.rival_strategy
    a, b = sorted((dell, player))
    return [
        base,
        # another true archetype, as if a switch had happened
        base.evolve(
            rival_strategy=replace(
                st, strategies=(RivalStrategy(dell, "harvester", JAN_2027, bad_years=0),)
            )
        ),
        # the same archetype with other switch draws behind it
        base.evolve(
            rival_strategy=replace(
                st,
                strategies=(
                    RivalStrategy(
                        dell, "cost_leader", 192, bad_years=2, reviewed_turn=JAN_2027, share=0.3
                    ),
                ),
            )
        ),
        # a hidden relation score the observed events do not explain
        base.evolve(rival_strategy=replace(st, relations=(Relation(a, b, -95.0),))),
        base.evolve(rival_strategy=replace(st, relations=(Relation(a, b, 60.0),))),
    ]


def _shown(state: GameState, loaded: LoadedData) -> str:
    dell = _co(state, "Dell")
    moves = list(state.rival_moves)
    text, facts = fallback_text(state, "headlines", state.turn, None)
    prompt = text_prompt("headlines", facts, state.player.name)
    out = {
        "intelligence": intelligence_out(state, loaded).model_dump(),
        "rivals": rivals_out(state, {}, loaded, moves, "all").model_dump(),
        "profile": rival_profile(state, dell, {}, loaded, moves).model_dump(),
        "news": [m.model_dump() for m in news_months(moves)],
        "headlines": [text, *prompt],
    }
    return json.dumps(out, sort_keys=True, default=str)


def test_true_strategies_switch_draws_and_relation_scores_change_nothing_shown(
    loaded: LoadedData,
) -> None:
    shown = [_shown(s, loaded) for s in _variants(loaded)]
    assert all(s == shown[0] for s in shown[1:])
    # and what is shown is the observed reading
    intel = json.loads(shown[0])["intelligence"]
    dell = next(r for r in intel["rivals"] if r["name"] == "Dell")
    assert dell["stance"] == "cool" and dell["moves_read"] == 5
    assert dell["guess"] is not None and dell["confidence"] in ("low", "medium", "high")
    for word in ("-95", "60.0", "bad_years", "reviewed"):
        assert word not in json.dumps(dell)


@pytest.mark.parametrize("seed", [1, 2])
def test_the_guess_is_stable_within_a_year(loaded: LoadedData, seed: int) -> None:
    state = _base(loaded)
    state = state.evolve(save_meta=replace(state.save_meta, master_seed=seed))
    one = intelligence_out(state, loaded)
    two = intelligence_out(state.evolve(turn=state.turn + 1), loaded)
    pick = {r.company_id: r.guess for r in one.rivals if r.name == "Dell"}
    assert pick == {r.company_id: r.guess for r in two.rivals if r.name == "Dell"}
