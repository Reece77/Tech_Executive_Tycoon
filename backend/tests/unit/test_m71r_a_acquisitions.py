"""M71r-A sub-task 2 (review 12 item 2, ruling 3): every acquisition and exit pays one price,
`valuation.price_cents`: the agreed price, never below the target's net cash on the books at
the moment it is paid, net cash counting a bank's reserves and securities and an insurer's
investments. The reproductions are review 12's (A02 a and b, A41, A42); the property is that
no acquisition creates cash."""

from __future__ import annotations

from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.helpers import fresh_game
from tests.unit.test_hiring_phases import Game
from tst.loader import LoadedData
from tst.sim.ledger import CASH, DEBT, USD, apply_entries
from tst.sim.mna import closing, deals, valuation
from tst.sim.mna.deals import BidForCompany
from tst.sim.mna.models import Deal
from tst.sim.state import GameState, target_file, with_deal, with_person_state

BIG = 10**13
RESERVES, SECURITIES, INVESTMENTS = (
    "1060_bank_reserves",
    "1320_bank_securities",
    "1330_insurer_investments",
)
DEPOSITS = "2310_deposits"


def _energised(game: Game) -> None:
    founder = game.state.founder_of(1)
    assert founder is not None
    ps = game.state.person_state(founder.id)
    game.state = with_person_state(game.state, replace(ps, energy=100))


def _startup(state: GameState, data: object = None) -> int:
    """A small private company to buy: the first unlisted rival with staff (a fresh world's
    startups come later; the deal rules are the same for any private target)."""
    return next(
        c.id
        for c in state.rivals()
        if c.alive
        and c.parent_id is None
        and not c.is_chain
        and not valuation.is_listed(state, c.id, _DATA[0])
    )


def _as_startup(state: GameState, company_id: int) -> GameState:
    from tst.sim.state import with_company

    return with_company(state, replace(state.company(company_id), is_startup=True))


def _private(game: Game, loaded: LoadedData) -> int:
    b, d = loaded.balance, loaded.game_data
    return next(
        c.id
        for c in game.state.rivals()
        if c.alive
        and c.parent_id is None
        and not valuation.is_listed(game.state, c.id, d)
        and deals.reservation_cents(game.state, c.id, game.balances, b, d) > 10**11
    )


def _held(balances: dict[tuple[int, str, str], int], company: int) -> int:
    """What the company holds that net cash counts, less what it owes."""
    return valuation.net_cash_cents(balances, company)


# --- A02 (a): a round raised under an accepted deal ---------------------------------------------


def test_cash_a_target_raises_under_the_deal_goes_to_its_sellers(loaded: LoadedData) -> None:
    """Review 12 R12-02 (a): Bluefinch was bid at its reservation ($1,048,287) with $88,629 of
    net cash, then raised $1,063,551 before closing; the player was +$31,846 in cash and owned
    the company. Now the price paid is the net cash at closing, and the player gains none."""
    b, d = loaded.balance, loaded.game_data
    game = Game(loaded, fresh_game(loaded, seed=3), cash=BIG)
    target = _startup(game.state)
    price = deals.reservation_cents(game.state, target, game.balances, b, d)
    _energised(game)
    founder = game.state.founder_of(1)
    assert founder is not None
    game.act(BidForCompany(founder.id, target, price, mode="brand"))
    deal = deals.open_deal(game.state, target)
    assert deal is not None and deal.status == "accepted"
    raised = 2 * price  # the round, booked as the rival's own funding round books it
    game.balances = {
        **game.balances,
        (target, CASH, USD): game.balances.get((target, CASH, USD), 0) + raised,
    }
    before = game.cash
    state, posted, _logs = closing.close_deal(game.state, deal, game.rng, game.balances, b, d)
    closed = next(x for x in state.deals if x.id == deal.id)
    assert closed.price_cents >= valuation.net_cash_cents(game.balances, target)
    after = apply_entries(game.balances, posted)
    assert after[(1, CASH, USD)] <= before  # the target's cash came over, at its price


def test_a_startup_under_an_agreed_sale_raises_no_round(
    loaded: LoadedData, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R12-02 (a)'s cause: nothing stopped a company under an accepted deal from raising."""
    from tst.sim.rivals import decisions

    game = Game(loaded, fresh_game(loaded, seed=3), cash=BIG)
    target = _startup(game.state)
    game.state = _as_startup(game.state, target)
    game.state = with_deal(game.state, Deal(1, 1, target, 10**8, 1.0, game.state.turn))
    asked: dict[int, float] = {}
    real = decisions.startup_funding

    def spy(state, company, draw, months, cost, balance, data):  # type: ignore[no-untyped-def]
        asked[company.id] = months
        return real(state, company, draw, months, cost, balance, data)

    monkeypatch.setattr(decisions, "startup_funding", spy)
    _state, _moves, _logs, entries = decisions.rival_month(
        game.state, game.rng, game.balances, loaded.balance, loaded.game_data
    )
    assert asked[target] == float("inf")  # never short of cash while sold
    assert not [e for e in entries if e.entity_id == target and e.memo == "Funding round"]


# --- A02 (b): a stale counter --------------------------------------------------------------------


def test_a_counter_below_todays_reservation_is_not_accepted(loaded: LoadedData) -> None:
    """R12-02 (b): Zoho countered at $180M, then held $1.016B of net cash; a $180M bid was
    still accepted, booking an $835.7M bargain gain. Now the old counter is stale: the target
    counters afresh from today's reservation."""
    b, d = loaded.balance, loaded.game_data
    game = Game(loaded, fresh_game(loaded), cash=BIG)
    target = _private(game, loaded)
    founder = game.state.founder_of(1)
    assert founder is not None
    reservation = deals.reservation_cents(game.state, target, game.balances, b, d)
    _energised(game)
    game.act(BidForCompany(founder.id, target, reservation // 2, mode="brand"))
    f = target_file(game.state, 1, target)
    assert f is not None and f.counter_cents is not None
    extra = 5 * f.counter_cents  # months of profit, or a round
    game.balances = {
        **game.balances,
        (target, CASH, USD): game.balances.get((target, CASH, USD), 0) + extra,
    }
    assert deals.reservation_cents(game.state, target, game.balances, b, d) > f.counter_cents
    _energised(game)
    game.act(BidForCompany(founder.id, target, f.counter_cents, mode="brand"))
    assert deals.open_deal(game.state, target) is None
    again = target_file(game.state, 1, target)
    assert again is not None and again.counter_cents is not None
    assert again.counter_cents > f.counter_cents
    assert again.counter_cents >= valuation.net_cash_cents(game.balances, target)


# --- A41: a bank's reserves and securities, an insurer's investments ------------------------------


def test_net_cash_counts_a_banks_reserves_and_securities_and_an_insurers_investments() -> None:
    """Review 12 R12-41: deposits were netted against cash, but the reserves and securities
    that back them were left out."""
    co = 7
    balances = {
        (co, CASH, USD): 100,
        (co, RESERVES, USD): 1_000,
        (co, SECURITIES, USD): 500,
        (co, INVESTMENTS, USD): 50,
        (co, DEBT, USD): -30,
        (co, DEPOSITS, USD): -1_200,
    }
    assert valuation.net_cash_cents(balances, co) == 100 + 1_000 + 500 + 50 - 30 - 1_200
    assert valuation.price_cents(10, balances, co) == 420
    assert valuation.price_cents(10_000, balances, co) == 10_000


# --- A42: the player's own sale ------------------------------------------------------------------


def test_the_players_own_sale_is_never_below_its_net_cash(loaded: LoadedData) -> None:
    """Review 12 R12-42: the player's sale price had no net-cash floor, unlike a rival's
    market cap."""
    from tests.unit.test_m13_public import listed
    from tst.sim.finance.captable import fd_shares
    from tst.sim.mna.exit import buyer_of, sell_company
    from tst.sim.state import public_of

    state = listed()
    public = public_of(state, 1)
    assert public is not None
    state = state.evolve(
        public_companies=tuple(
            replace(p, price_cents=1) if p.company_id == 1 else p for p in state.public_companies
        )
    )
    buyer = buyer_of(state)
    assert buyer is not None
    hoard = 10**12
    balances = {(1, CASH, USD): hoard, (buyer, CASH, USD): 10**14}
    out, posted, _ = sell_company(state, 1, loaded.balance, loaded.game_data, balances)
    sale = next(dl for dl in out.deals if dl.target_id == 1 and dl.status == "closed")
    assert sale.price_cents >= hoard
    assert sale.price_cents % fd_shares(state, 1) == 0
    after = apply_entries(balances, posted)
    assert after[(buyer, CASH, USD)] == 10**14 - sale.price_cents


# --- The property: no acquisition creates cash ----------------------------------------------------


@settings(max_examples=60, deadline=None)
@given(
    cash=st.integers(0, 10**12),
    reserves=st.integers(0, 10**12),
    securities=st.integers(0, 10**12),
    debt=st.integers(0, 10**12),
    deposits=st.integers(0, 10**12),
    agreed=st.integers(1, 10**12),
    brand=st.booleans(),
)
def test_no_acquisition_creates_cash(
    loaded: LoadedData,
    cash: int,
    reserves: int,
    securities: int,
    debt: int,
    deposits: int,
    agreed: int,
    brand: bool,
) -> None:
    """Whatever the target holds and owes and whatever was agreed, an all-cash closing leaves
    the buyer and its new company together with no more net cash than the buyer had alone."""
    d = loaded.game_data
    state = _STATE[0]
    target = _startup(state)
    balances = {
        (1, CASH, USD): 10**14,
        (target, CASH, USD): cash,
        (target, RESERVES, USD): reserves,
        (target, SECURITIES, USD): securities,
        (target, DEBT, USD): -debt,
        (target, DEPOSITS, USD): -deposits,
        (target, "3000_common_equity", USD): -(cash + reserves + securities - debt - deposits),
    }
    deal = Deal(1, 1, target, agreed, 1.0, state.turn, mode="brand" if brand else "integrate")
    _s, posted, _a = closing.settle(state, deal, (), balances, loaded.balance, d)
    after = apply_entries(balances, posted)
    paid = -sum(
        x.amount
        for e in posted
        if e.entity_id == 1
        for x in e.lines
        if x.account == CASH and x.amount < 0
    )
    assert paid == max(agreed, valuation.net_cash_cents(balances, target))
    together = _held(after, 1) + _held(after, target)
    assert together <= _held(balances, 1)


_STATE: list[GameState] = []
_DATA: list[object] = []


@pytest.fixture(autouse=True)
def _state(loaded: LoadedData) -> None:
    if not _STATE:
        _STATE.append(fresh_game(loaded))
        _DATA.append(loaded.game_data)
