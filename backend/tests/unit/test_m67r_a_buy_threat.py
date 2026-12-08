"""M67r-A sub-task 3 (review 11 #12, F28): M62's buy-a-threat under ADR-0010's rules, as a
player's deal: a listed target's board bar and a tender, no subsidiary buyers, and the
target's rows cleared when it is folded in."""

from __future__ import annotations

from dataclasses import replace

from tests.helpers import fresh_game
from tests.unit.test_hiring_phases import Game
from tst.loader import LoadedData
from tst.sim.data_models import Balance
from tst.sim.ledger import CASH, GENERAL_ADMIN
from tst.sim.mna import valuation
from tst.sim.mna.integration import _clear_rows
from tst.sim.mna.models import RivalListing
from tst.sim.research.models import ResearchProject
from tst.sim.rivals.strategy import reactions
from tst.sim.rivals.strategy.models import PriceWar, RivalStrategy
from tst.sim.rng import RngFactory
from tst.sim.state import (
    CompanyState,
    GameState,
    with_company,
    with_research_project,
    with_rival_listing,
)

JAN_2026 = 192


def _co(state: GameState, name: str) -> CompanyState:
    return next(c for c in state.companies if c.name == name)


def _listed(game: Game) -> tuple[CompanyState, CompanyState]:
    """A listed incumbent target and another incumbent buyer."""
    b, d = game.loaded.balance, game.loaded.game_data
    listed = [c for c in game.state.rivals() if valuation.is_listed(game.state, c.id, d)]
    target = listed[0]
    buyer = next(c for c in game.state.rivals() if c.id != target.id and not c.is_startup)
    assert valuation.market_cap_cents(game.state, target.id, game.balances, b, d)
    return target, buyer


def _with_mna(balance: Balance, **board_tender: object) -> Balance:
    mna = balance.mna
    board = mna.board.model_copy(
        update={k: v for k, v in board_tender.items() if k in ("bar", "sd")}
    )
    tender = mna.tender.model_copy(update={k: v for k, v in board_tender.items() if k == "cap"})
    return balance.model_copy(
        update={"mna": mna.model_copy(update={"board": board, "tender": tender})}
    )


def _gen(game: Game) -> object:
    return RngFactory(1).stream(game.state.turn, "strategy", 1, 0, game.state.turn, 2)


def test_a_listed_threat_costs_at_least_the_boards_bar(loaded: LoadedData) -> None:
    game = Game(loaded, fresh_game(loaded).evolve(turn=JAN_2026))
    target, _ = _listed(game)
    b, d = loaded.balance, loaded.game_data
    cap = valuation.market_cap_cents(game.state, target.id, game.balances, b, d) or 0
    bid = reactions.listed_bid_cents(game.state, target.id, game.balances, b, d)
    assert bid * 100 >= cap * (100 + round(b.mna.board.bar * 100))


def test_the_board_accepts_at_its_bar_and_a_failed_tender_costs_a_fee(
    loaded: LoadedData,
) -> None:
    game = Game(loaded, fresh_game(loaded).evolve(turn=JAN_2026))
    target, buyer = _listed(game)
    d = loaded.game_data
    b = _with_mna(loaded.balance, sd=0.0)
    price = reactions.listed_bid_cents(game.state, target.id, game.balances, b, d)
    state, move, entries = reactions.approach(
        game.state,
        buyer,
        target,
        price,
        _gen(game),
        game.balances,
        b,
        d,  # type: ignore[arg-type]
    )
    assert move.action == "buy_threat" and entries == ()
    assert any(x.target_id == target.id for x in state.deals)
    # a bar no premium reaches, and tenders that never succeed
    hard = _with_mna(loaded.balance, bar=10.0, sd=0.0, cap=0.0)
    state, move, entries = reactions.approach(
        game.state,
        buyer,
        target,
        price,
        _gen(game),
        game.balances,
        hard,
        d,  # type: ignore[arg-type]
    )
    assert move.action == reactions.TENDER_FAILED
    assert not any(x.target_id == target.id for x in state.deals)
    (entry,) = entries
    assert {x.account for x in entry.lines} == {GENERAL_ADMIN, CASH}
    assert entry.entity_id == buyer.id
    # the failed tender starts the buyer's cooldown
    assert reactions._last_buy(state)[buyer.id] == state.turn


def test_a_subsidiary_never_buys_a_threat(loaded: LoadedData) -> None:
    game = Game(loaded, fresh_game(loaded).evolve(turn=JAN_2026))
    target, buyer = _listed(game)
    state = with_company(game.state, replace(buyer, parent_id=target.id))
    b, d = loaded.balance, loaded.game_data
    assert reactions.threat(state, state.company(buyer.id), game.balances, b, d) is None


def test_a_folded_in_targets_rows_are_cleared(loaded: LoadedData) -> None:
    state = fresh_game(loaded).evolve(turn=JAN_2026)
    target = _co(state, "Dell")
    other = next(c for c in state.rivals() if c.id != target.id and not c.is_startup)
    state = with_rival_listing(state, RivalListing(target.id, sentiment=1.1))
    state = with_research_project(
        state, ResearchProject(900, target.id, "ai", None, JAN_2026 - 3, end_turn=JAN_2026 + 9)
    )
    st = state.rival_strategy
    strategies = tuple(
        sorted(
            (
                *(x for x in st.strategies if x.company_id != target.id),
                RivalStrategy(target.id, "consolidator", JAN_2026),
            ),
            key=lambda x: x.company_id,
        )
    )
    war = PriceWar(target.id, other.id, 1, "smb", JAN_2026, JAN_2026 + 6)
    state = state.evolve(rival_strategy=replace(st, strategies=strategies, wars=(war,)))
    out = _clear_rows(state, target.id)
    assert not any(x.company_id == target.id for x in out.rival_listings)
    assert all(not p.is_active for p in out.research_projects if p.company_id == target.id)
    assert not any(x.company_id == target.id for x in out.rival_strategy.strategies)
    assert not out.rival_strategy.wars
    assert any(x.company_id == other.id for x in out.rival_strategy.strategies) == any(
        x.company_id == other.id for x in state.rival_strategy.strategies
    )
