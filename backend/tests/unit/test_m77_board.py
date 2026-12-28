"""M77 (formulas.md 71.1-71.2): the board's yearly expectations, how confidence follows them,
the decisions it votes on with a reason for every no, and its warnings."""

from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.unit.test_board import board_after
from tst.loader import LoadedData, load_all
from tst.sim.data_models import Balance
from tst.sim.finance import board_year as by
from tst.sim.finance.board import average_confidence, board_month, growth_term
from tst.sim.finance.board_models import BoardYear
from tst.sim.products.models import Product
from tst.sim.rng import RngFactory
from tst.sim.state import GameState, with_company, with_product, with_seat

CASH = 10_000_000_000  # cents: a long runway
RNG = RngFactory(7)


def grown(loaded: LoadedData, rate: float = 0.04) -> GameState:
    """After a Series B, MRR growing `rate` a month."""
    state = board_after(loaded, "b")
    mrr = tuple(round(1_000_000 * (1 + rate) ** i) for i in range(13))
    return with_company(state, replace(state.player, mrr_history=mrr))


def at(state: GameState, confidence: float) -> GameState:
    for s in state.board(1):
        if s.confidence is not None:
            state = with_seat(state, replace(s, confidence=confidence))
    return state


def play(loaded: LoadedData, state: GameState, n: int = 1, cash: int = CASH) -> GameState:
    for _ in range(n):
        state, _ = board_month(state, {1: cash}, loaded.balance, loaded.game_data, RNG)
        state = replace(state, turn=state.turn + 1)
    return state


def year_of(**changes: object) -> BoardYear:
    base = BoardYear(
        company_id=1,
        year=2010,
        set_turn=0,
        money_kind="runway",
        money_target=9.0,
        milestone="launch",
        leniency=2.0,
        growth_target=0.4,
        growth_now=0.5,
        money_now=12.0,
    )
    return replace(base, **changes)  # type: ignore[arg-type]


def with_year(state: GameState, y: BoardYear) -> GameState:
    return state.evolve(board_room=state.board_room.with_year(y))


def test_one_call_site_draws_the_stream() -> None:
    """ADR-0013: `board_year` is drawn only by `board_draw`."""
    root = Path(__file__).resolve().parents[2] / "tst"
    call = re.compile(r'\.stream\([^)]*"board_year"')
    hits = [p.name for p in root.rglob("*.py") if call.search(p.read_text(encoding="utf-8"))]
    assert hits == ["board_year.py"]


def test_the_year_is_set_once_and_seeded(loaded: LoadedData) -> None:
    state = play(loaded, grown(loaded), 3)
    (y,) = state.board_room.years
    assert (y.year, y.set_turn) == (2010, 0)
    assert play(loaded, grown(loaded), 3) == state
    # the target fades last half-year's growth, at most the Series B's expectation
    g6 = (1.04**12) - 1
    cfg = loaded.balance.board_room.expect
    assert y.growth_target is not None
    assert 0.9 * cfg.growth_fade * g6 - 0.01 <= y.growth_target <= 1.1 * cfg.growth_fade * g6 + 0.01
    assert 0 <= y.leniency <= loaded.balance.board_room.decide.leniency
    later = play(loaded, state, 10)
    assert [x.year for x in later.board_room.years] == [2010, 2011]


def test_what_was_live_before_the_board_first_looked_does_not_count(loaded: LoadedData) -> None:
    """A scenario starts with a product launched in the month its board first sits (M51's
    dynasty): that is no launch the board asked for. One in a later month is, and so is one in
    a later year's January, before that month's meeting."""
    b, d = loaded.balance, loaded.game_data

    def live(turn: int) -> GameState:
        sold = Product(900, 1, "b2b_saas", "Ledger", "live", 50.0, 0.0, 30.0, 0, 0, turn)
        return replace(with_product(grown(loaded), sold), turn=turn)

    asked = year_of(milestone="launch", set_turn=12, year=2011)
    here = live(12)
    assert not by._reached(here, asked, b, d, first=True)
    assert not by._reached(replace(here, turn=13), asked, b, d)
    assert by._reached(here, asked, b, d)
    assert by._reached(live(13), asked, b, d)


def test_a_company_without_directors_has_no_year(loaded: LoadedData) -> None:
    state = board_after(loaded, "seed")
    alone = state.evolve(seats=tuple(s for s in state.seats if s.kind == "common"))
    assert play(loaded, alone).board_room.years == ()


def test_confidence_follows_progress(loaded: LoadedData) -> None:
    """Met expectations lift the target by E and missed ones lower it, by the keys' points."""
    b = loaded.balance
    state = grown(loaded)
    met = with_year(state, year_of(milestone_turn=0))
    behind = with_year(state, year_of(growth_now=0.1, money_now=2.0, milestone="region", year=2009))
    points = b.board_room.expect.points
    assert by.expectation_points(met, 1, b) == sum(points.values())
    # runway behind is 14.6's to judge: only the other two count here
    assert by.expectation_points(behind, 1, b) == -(points["growth"] + points["milestone"])
    thin = year_of(growth_now=0.1, milestone="region", year=2009)
    thin = replace(thin, money_kind="margin", money_target=0.2, money_now=0.0)
    assert by.expectation_points(with_year(state, thin), 1, b) == -sum(points.values())
    assert by.expectation_points(state, 1, b) == 0


def test_growth_is_judged_by_the_years_target(loaded: LoadedData) -> None:
    """Playtest 8's board: a large company growing as asked is no longer marked down against
    its Series B's 100% a year."""
    b = loaded.balance
    state = grown(loaded, 0.02)  # 27% a year
    assert growth_term(state, 1, b) < -10
    assert growth_term(with_year(state, year_of(growth_target=0.22)), 1, b) > 0


def test_every_refusal_gives_its_reason(loaded: LoadedData) -> None:
    b = loaded.balance
    state = at(with_year(grown(loaded), year_of(growth_now=0.1)), 30.0)
    for decision in ("ipo", "deal", "raise"):
        why = by.vote(state, 1, decision, b)  # type: ignore[arg-type]
        line = by.published_line(state, 1, decision, b)  # type: ignore[arg-type]
        assert why is not None and line is not None
        assert f"below {line:.0f} confidence" in why and "it is at 30" in why
        assert "growth of at least 40% a year, and it sees 10% a year" in why
        assert "What would change its mind: growth back above 40% a year" in why
    # with every expectation met, or none set, it still says why
    for y in (year_of(milestone_turn=0), None):
        bare = at(grown(loaded), 30.0)
        why = by.vote(bare if y is None else with_year(bare, y), 1, "ipo", b)
        assert why is not None and "What would change its mind" in why


def test_the_true_line_is_never_above_the_published_one(loaded: LoadedData) -> None:
    b = loaded.balance
    base = with_year(grown(loaded), year_of(leniency=3.0))
    assert by.vote(at(base, 50.0), 1, "ipo", b) is None
    assert by.vote(at(base, 47.5), 1, "ipo", b) is None  # within the leniency
    assert by.vote(at(base, 46.5), 1, "ipo", b) is not None
    # the screen's words never tell how much room there is
    for a, c in ((0.0, 4.0), (1.0, 3.0)):
        one = at(with_year(base, year_of(leniency=a)), 47.5)
        two = at(with_year(base, year_of(leniency=c)), 47.5)
        assert by.published_problem(one, 1, "ipo", b) == by.published_problem(two, 1, "ipo", b)
        assert by.published_problem(one, 1, "ipo", b) is not None


def test_a_warning_comes_before_the_line_and_only_once(loaded: LoadedData) -> None:
    b = loaded.balance
    base = grown(loaded)
    base = with_company(base, replace(base.player, stage=3))
    state = at(with_year(base, year_of(growth_now=0.1)), 55.0)
    state, logs = by.warnings_month(state, 1, b)
    (log,) = logs
    assert log.template == "board_line_near"
    params = dict(log.params)
    assert params["line"] == "50" and params["state"] == "close to"
    assert "growth" in str(params["expected"]) and "growth" in str(params["fix"])
    state, again = by.warnings_month(state, 1, b)
    assert again == ()
    # a lower line brings its own warning; one letter covers the lines above it
    state, deal = by.warnings_month(at(state, 44.0), 1, b)
    assert [dict(x.params)["line"] for x in deal] == ["40"]
    # well clear of the lines, the warning is spent and a later fall warns again
    state, _ = by.warnings_month(at(state, 75.0), 1, b)
    state, fresh = by.warnings_month(at(state, 55.0), 1, b)
    assert len(fresh) == 1


def test_a_verdict_in_december(loaded: LoadedData) -> None:
    b = loaded.balance
    state = replace(at(with_year(grown(loaded), year_of(milestone_turn=0)), 60.0), turn=11)
    judged = by.verdict_month(state, 1, b)
    assert average_confidence(judged, 1) == pytest.approx(60 + b.board_room.expect.verdict_points)
    (y,) = judged.board_room.years
    assert y.verdict == 3
    assert by.verdict_month(judged, 1, b) == judged


BALANCE: Balance = load_all(Path(__file__).resolve().parents[2] / "data").balance


@settings(max_examples=40, deadline=None)
@given(
    st.floats(-1, 5),
    st.one_of(st.none(), st.floats(0, 60)),
    st.sampled_from(["launch", "region", "ipo_ready"]),
    st.integers(0, 11),
)
def test_the_points_stay_within_their_sum(
    growth: float, money: float | None, milestone: str, turn: int
) -> None:
    y = year_of(growth_now=growth, money_now=money, milestone=milestone)
    each = by.expectations(y, turn, BALANCE)
    assert {e.key for e in each} == {"growth", "money", "milestone"}
    assert all(e.label and e.now for e in each)
    assert all(e.fix for e in each if e.status != "met")
