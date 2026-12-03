"""M62 sub-task 6 (docs/formulas.md 67.6): the analysts' guess reads observed moves and the
price position only; too few moves give no guess; weak analysts read with more noise."""

from __future__ import annotations

import math

from hypothesis import given
from hypothesis import strategies as st

from tests.helpers import fresh_game
from tst.loader import LoadedData
from tst.sim.rivals.models import RivalMove
from tst.sim.rivals.strategy.config import ARCHETYPES
from tst.sim.rivals.strategy.guess import LEVER_OF_MOVE, guess, observed_moves, scores
from tst.sim.rng import RngFactory
from tst.sim.state import CompanyState, GameState

JAN_2027 = 204


def _co(state: GameState, name: str) -> CompanyState:
    return next(c for c in state.companies if c.name == name)


def _with_moves(loaded: LoadedData, actions: list[str]) -> tuple[GameState, CompanyState]:
    state = fresh_game(loaded).evolve(turn=JAN_2027 + 6)
    dell = _co(state, "Dell")
    moves = tuple(
        RivalMove(id=800_000 + i, company_id=dell.id, turn=state.turn - i, action=a, detail="x")
        for i, a in enumerate(actions)
    )
    return state.evolve(rival_moves=(*state.rival_moves, *moves)), dell


def test_too_few_moves_give_no_guess(loaded: LoadedData) -> None:
    b, data = loaded.balance, loaded.game_data
    state, dell = _with_moves(loaded, ["price_cut"] * (b.strategy.guess.min_moves - 1))
    g = guess(state, dell, RngFactory(1), b, data)
    assert g.archetype is None and g.confidence is None


def test_moves_outside_the_window_are_not_read(loaded: LoadedData) -> None:
    b = loaded.balance
    state, dell = _with_moves(loaded, ["price_cut"] * 4)
    later = state.evolve(turn=state.turn + b.strategy.guess.window + 4)
    assert observed_moves(state, dell.id, b.strategy.guess.window) == {"price_cut": 4}
    assert observed_moves(later, dell.id, b.strategy.guess.window) == {}


def test_a_clear_signature_without_noise_reads_true(loaded: LoadedData) -> None:
    """Price cuts and cost cuts at three-quarters of the reference price: a cost leader."""
    b, data = loaded.balance, loaded.game_data
    moves = {"price_cut": 8, "cut_costs": 6, "quality_push": 2}
    s = scores(moves, math.log(0.75), [0.0] * len(ARCHETYPES), b, data)
    assert max(s, key=lambda k: s[k]) == "cost_leader"
    s = scores({"price_rise": 8, "research": 8}, math.log(1.3), [0.0] * len(ARCHETYPES), b, data)
    assert max(s, key=lambda k: s[k]) == "premium_innovator"


def test_the_guess_is_seeded_and_weak_analysts_err_more(loaded: LoadedData) -> None:
    b, data = loaded.balance, loaded.game_data
    state, dell = _with_moves(loaded, ["price_cut"] * 5 + ["cut_costs"] * 3)
    one = guess(state, dell, RngFactory(4), b, data, skill=10.5)
    assert one == guess(state, dell, RngFactory(4), b, data, skill=10.5)
    clear = guess(state, dell, RngFactory(4), b, data, skill=10_000.0).archetype  # no noise
    right = {skill: 0 for skill in (3.0, 15.0)}
    for seed in range(1, 61):
        for skill in right:
            g = guess(state, dell, RngFactory(seed), b, data, skill=skill)
            right[skill] += g.archetype == clear
    assert right[3.0] < right[15.0]


@given(st.dictionaries(st.sampled_from(sorted(set(LEVER_OF_MOVE.values()))), st.integers(0, 20)))
def test_every_archetype_gets_a_finite_score(loaded: LoadedData, moves: dict[str, int]) -> None:
    s = scores(moves, None, [0.0] * len(ARCHETYPES), loaded.balance, loaded.game_data)
    assert set(s) == set(ARCHETYPES) and all(math.isfinite(v) for v in s.values())
