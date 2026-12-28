"""M77 (formulas.md 71.3): the board's requests and the CEO's asks."""

from __future__ import annotations

from dataclasses import replace
from itertools import pairwise

import pytest

from tests.unit.test_m77_board import at, grown, with_year, year_of
from tst.loader import LoadedData
from tst.sim.actions import apply_action
from tst.sim.errors import FinanceRuleError
from tst.sim.finance import board_requests as br
from tst.sim.finance.board import average_confidence, board_month
from tst.sim.finance.board_models import BoardRequest
from tst.sim.finance.board_requests import AnswerBoardRequest, AskBoard
from tst.sim.rng import RngFactory
from tst.sim.state import GameState

RNG = RngFactory(11)


def request(kind: str = "cut_burn", **changes: object) -> BoardRequest:
    base = BoardRequest(
        company_id=1,
        made_turn=0,
        kind=kind,
        firmness=0.5,
        share=0.2 if kind == "cut_burn" else 0.0,
        baseline_cents=1_000_000 if kind == "cut_burn" else 0,
        months=6,
    )
    return replace(base, **changes)  # type: ignore[arg-type]


def asked(loaded: LoadedData, r: BoardRequest, confidence: float = 60.0) -> GameState:
    state = at(with_year(grown(loaded), year_of()), confidence)
    return state.evolve(board_room=state.board_room.with_request(r))


def act(loaded: LoadedData, state: GameState, action: object) -> GameState:
    return apply_action(
        state,
        action,  # type: ignore[arg-type]
        RNG,
        loaded.balance,
        loaded.game_data,
        {},
        seq=1,
    ).new_state


def month(loaded: LoadedData, state: GameState, burn: int, turn: int) -> GameState:
    state = replace(state, turn=turn)
    new, _ = br.requests_month(state, 1, 9, 60.0, lambda: burn, RNG, loaded.balance)
    return new


def moved(before: GameState, after: GameState) -> float:
    a, b = average_confidence(after, 1), average_confidence(before, 1)
    assert a is not None and b is not None
    return a - b


def test_one_request_at_a_time_and_seeded(loaded: LoadedData) -> None:
    b = loaded.balance
    state = at(grown(loaded), 40.0)

    def play(s: GameState) -> GameState:
        for _ in range(60):
            s, _ = board_month(s, {1: 5_000_000}, b, loaded.game_data, RNG)
            s = replace(at(s, 40.0), turn=s.turn + 1)
        return s

    out = play(state)
    made = [r.made_turn for r in out.board_room.requests]
    assert len(made) >= 2
    assert min(y - x for x, y in pairwise(made)) >= b.board_room.request.spacing
    assert all(r.status == "lapsed" for r in out.board_room.requests[:-1])
    assert play(state) == out


def test_each_answer_moves_confidence(loaded: LoadedData) -> None:
    cfg = loaded.balance.board_room.request
    state = asked(loaded, request())
    accepted = act(loaded, state, AnswerBoardRequest(1, "accept"))
    assert moved(state, accepted) == pytest.approx(cfg.accepted)
    (r,) = accepted.board_room.requests
    assert (r.status, r.deadline_turn) == ("accepted", 6)
    refused = act(loaded, state, AnswerBoardRequest(1, "refuse"))
    assert moved(state, refused) == pytest.approx(-cfg.refused)
    assert br.remembered(refused, 1, loaded.balance) == 1
    late = replace(refused, turn=cfg.memory_months)
    assert br.remembered(late, 1, loaded.balance) == 0
    lapsed = month(loaded, state, 1_000_000, cfg.lapse)
    assert moved(state, lapsed) == pytest.approx(-cfg.lapsed)
    assert cfg.lapsed > cfg.refused  # silence costs more than an honest no


def test_an_accepted_request_is_kept_or_missed(loaded: LoadedData) -> None:
    cfg = loaded.balance.board_room.request
    state = act(loaded, asked(loaded, request()), AnswerBoardRequest(1, "accept"))
    assert month(loaded, state, 900_000, 3).board_room.requests[0].status == "accepted"
    kept = month(loaded, state, 800_000, 3)
    assert kept.board_room.requests[0].status == "kept"
    assert moved(state, kept) == pytest.approx(cfg.kept)
    missed = month(loaded, state, 900_000, 6)
    assert missed.board_room.requests[0].status == "missed"
    assert moved(state, missed) == pytest.approx(-cfg.missed)


def test_accepting_an_independent_seats_one(loaded: LoadedData) -> None:
    state = asked(loaded, request("independent", months=1))
    after = act(loaded, state, AnswerBoardRequest(1, "accept"))
    kinds = [s.kind for s in after.board(1)]
    assert kinds.count("independent") == [s.kind for s in state.board(1)].count("independent") + 1
    assert after.board_room.requests[0].status == "kept"


def test_negotiating_once_softens_drops_or_stands(loaded: LoadedData) -> None:
    easy, hard = request(firmness=0.0), request(firmness=2.0)
    commit = act(loaded, asked(loaded, easy), AnswerBoardRequest(1, "negotiate", "commit"))
    assert commit.board_room.requests[0].share == pytest.approx(0.1)
    explain = act(loaded, asked(loaded, easy), AnswerBoardRequest(1, "negotiate", "explain"))
    assert explain.board_room.requests[0].deadline_turn == 9
    push = act(loaded, asked(loaded, easy), AnswerBoardRequest(1, "negotiate", "push_back"))
    assert push.board_room.requests[0].status == "dropped"
    assert br.remembered(push, 1, loaded.balance) == 0
    stands = act(loaded, asked(loaded, hard), AnswerBoardRequest(1, "negotiate", "commit"))
    assert stands.board_room.requests[0].status == "open"
    with pytest.raises(FinanceRuleError, match="already argued"):
        act(loaded, stands, AnswerBoardRequest(1, "negotiate", "explain"))


def test_an_answer_never_tells_the_firmness(loaded: LoadedData) -> None:
    """Two requests that differ only in firmness, on the same side of the score, read the same."""
    out = []
    for firmness in (1.5, 2.0):
        state = asked(loaded, request(firmness=firmness))
        result = apply_action(
            state,
            AnswerBoardRequest(1, "negotiate", "commit"),
            RNG,
            loaded.balance,
            loaded.game_data,
            {},
            seq=1,
        )
        out.append(result.log_items)
    assert out[0] == out[1]


def test_asks_are_answered_from_expectations_and_confidence(loaded: LoadedData) -> None:
    b = loaded.balance
    good = at(with_year(grown(loaded), year_of(milestone_turn=0)), 46.0)
    yes = act(loaded, good, AskBoard(1, "ipo"))
    (answer,) = yes.board_room.asks
    assert answer.granted and "46" in answer.reason
    from tst.sim.finance.board_year import published_line, vote

    assert (
        published_line(yes, 1, "ipo", b) == b.ipo.board_min_confidence - b.board_room.ask.ipo_ease
    )
    assert vote(yes, 1, "ipo", b) is None  # playtest 8's 46 confidence, with a year on course
    bad = at(with_year(grown(loaded), year_of(growth_now=0.1, leniency=0.0)), 46.0)
    no = act(loaded, bad, AskBoard(1, "ipo"))
    (answer,) = no.board_room.asks
    assert not answer.granted
    assert "growth of at least 40% a year, and it sees 10% a year" in answer.reason
    assert "What would change its mind" in answer.reason
    with pytest.raises(FinanceRuleError, match="ask again in"):
        act(loaded, no, AskBoard(1, "ipo"))


def test_a_refusal_is_remembered_when_asking(loaded: LoadedData) -> None:
    state = at(with_year(grown(loaded), year_of(leniency=0.0, milestone_turn=None)), 44.0)
    # 44 + 4 (growth and money met) = 48 against 47
    assert act(loaded, state, AskBoard(1, "ipo")).board_room.asks[0].granted
    refused = state.evolve(board_room=state.board_room.with_request(request(status="refused")))
    answer = act(loaded, refused, AskBoard(1, "ipo")).board_room.asks[0]
    assert not answer.granted and "remembers a request" in answer.reason


def test_a_mandate_and_a_budget(loaded: LoadedData) -> None:
    from tst.sim.finance.board_year import published_line

    b = loaded.balance
    state = at(with_year(grown(loaded), year_of(milestone_turn=0)), 60.0)
    mandate = act(loaded, state, AskBoard(1, "deal"))
    assert published_line(state, 1, "deal", b) == b.board_room.decide.deal_line
    assert published_line(mandate, 1, "deal", b) is None
    budget = act(loaded, state, AskBoard(1, "budget"))
    # a short runway no longer pulls confidence down while the budget runs
    plain, _ = board_month(state, {1: 0}, b, loaded.game_data, RNG)
    agreed, _ = board_month(budget, {1: 0}, b, loaded.game_data, RNG)
    assert moved(plain, agreed) > 0


def test_a_script_that_never_opens_regions_agrees_to_wait(loaded: LoadedData) -> None:
    """A sensible player promises what costs nothing (tst.balance.sensible): blitzscale, which
    never opens a region, accepts `delay_region`; a script that may open one does not."""
    from tst.balance.game import Game
    from tst.balance.sensible import HOME_ONLY, board_requests

    status = {}
    for home in (True, False):
        state = asked(loaded, request(kind="delay_region"))
        game = Game(loaded, state, {})
        if home:
            game.notes[HOME_ONLY] = 1
        board_requests(game)
        status[home] = game.state.board_room.requests[-1].status
    assert status[True] in ("accepted", "kept")
    assert status[False] in ("dropped", "refused")
