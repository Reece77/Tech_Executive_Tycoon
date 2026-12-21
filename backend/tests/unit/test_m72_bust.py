"""M72 sub-task 2 (review 12 item 22): the dot-com bust bites seed rounds.

Playtest 7 (P12, Pc6, Pc7): in a 2000 start, August 2001, every seed firm offered on a company
with a live product and about $12k of ARR. The test reproduces that (on `main` before M72 the
four firms answered about 95% of the time) and asks for at most 1 offer in 4 firms on a
$2k-ARR company (the brief), while a company with traction still raises."""

from __future__ import annotations

from dataclasses import replace

from tst.balance import m50
from tst.balance.game import PLAYER
from tst.sim.calendar import MONTHS_PER_YEAR, ym_to_turn
from tst.sim.finance.fundraising import deliver_term_sheets
from tst.sim.finance.models import FundingRound
from tst.sim.rng import RngFactory
from tst.sim.state import GameState, with_company, with_round

ROUND = 900
SEEDS = 40


def _seed_round_state(
    arr_dollars: int, year: int = 2001, month: int = 8, start: int = 2000
) -> GameState:
    """A `start` game's player company in `year`-`month` with a live product, `arr_dollars` of
    ARR and a seed round opening."""
    game = m50.start(1, start)
    turn = ym_to_turn(year, month)
    state = replace(game.state, turn=turn)
    mrr = arr_dollars * 100 // MONTHS_PER_YEAR
    state = with_company(state, replace(state.company(PLAYER), mrr_history=(mrr,) * 13))
    rival = next(p for p in state.products if p.status == "live" and p.company_id != PLAYER)
    live = replace(rival, id=max(p.id for p in state.products) + 1, company_id=PLAYER)
    state = state.evolve(products=(*state.products, live))
    return with_round(
        state,
        FundingRound(
            id=ROUND,
            company_id=PLAYER,
            series="seed",
            status="open",
            target_cents=150_000_000,
            opened_turn=turn,
            expires_turn=turn + 2,
        ),
    )


def _offer_rate(state: GameState) -> float:
    """Term sheets per seed firm answering in the month, over SEEDS seeds."""
    loaded = m50.loaded()
    data = loaded.game_data
    firms = [f for f in data.investors if "seed" in f.series and _founded(f, state.turn)]
    sheets = 0
    for seed in range(SEEDS):
        out, _ = deliver_term_sheets(state, RngFactory(seed), loaded.balance, data)
        sheets += len(out.sheets_of(ROUND))
    return sheets / (SEEDS * len(firms))


def _founded(firm: object, turn: int) -> bool:
    answers = getattr(firm, "answers_in", None)  # M72; before it every firm answered
    return answers(turn) if answers is not None else True


def test_august_2001_offers_at_most_one_in_four_firms() -> None:
    """P12's reproduction: a $2k-ARR company with a live product in August 2001."""
    rate = _offer_rate(_seed_round_state(2_000))
    assert rate <= 0.25, rate


def test_the_bust_still_funds_traction() -> None:
    """A company past the bust's seed gate ($100k ARR) still raises in August 2001, more often
    than one without; and the same $2k company raised more easily in the bubble (March 2000)."""
    traction = _offer_rate(_seed_round_state(200_000))
    bare = _offer_rate(_seed_round_state(2_000))
    bubble = _offer_rate(_seed_round_state(2_000, 2000, 3))
    assert traction >= 2 * bare and traction >= 0.5, (traction, bare)
    assert bubble >= 0.75, bubble


def test_the_bust_bites_a_1995_start_too() -> None:
    """The acceptance's second start: a 1995 game reaches August 2001 in the same bust."""
    rate = _offer_rate(_seed_round_state(2_000, start=1995))
    assert rate <= 0.25, rate
