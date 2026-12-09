"""M67r-A sub-task 1 (review 11 #10, ruling 4): a target is worth at least its net cash, for
the player's bids and rivals' alike; a price below book equity books a bargain-purchase gain,
never negative goodwill. The reproductions: Bank of America buying Silicon Valley Bank and
Adyen buying American Express (M62's buy-a-threat, review 11 F08: $5.61B paid for $21.68B of
cash), and the player's $4.37B bid for a cash-rich Adyen (+$15.7B)."""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from tests.helpers import fresh_game
from tests.unit.test_hiring_phases import Game
from tst.loader import LoadedData
from tst.sim.ledger import CASH, DEBT, GOODWILL, USD, apply_entries
from tst.sim.mna import deals, valuation
from tst.sim.mna import formulas as mf
from tst.sim.mna.deals import BidForCompany
from tst.sim.mna.models import Deal
from tst.sim.state import GameState

SVB_CASH = 21_680_000_000_00  # review 11 F08: Silicon Valley Bank's cash at turn 201
AMEX_CASH = 23_130_000_000_00  # American Express's at turn 211
ADYEN_CASH = 20_000_000_000_00  # a cash-rich Adyen for the player's bid
PLAYER_BID = 4_370_000_000_00  # F08's bid
BIG = 50_000_000_000_00
NET_CASH_LIABILITIES = (DEBT, "2310_deposits", "2320_claims_reserves")


MRR = 100_000_000_00  # $100M a month: ARR well above mna.min_arr_cents, so V_f is ARR x m


def _id(state: GameState, name: str) -> int:
    return next(c.id for c in state.companies if c.name == name)


def _earning(state: GameState, name: str) -> GameState:
    """The target with two months of $100M revenue at a 20% margin: valued at ARR x m (28.1),
    which is far below the cash it is given (review 11 F08's case)."""
    from dataclasses import replace

    from tst.sim.state import with_company

    company = state.company(_id(state, name))
    return with_company(
        state, replace(company, mrr_history=(MRR, MRR), op_history=(MRR // 5, MRR // 5))
    )


def _net_cash(balances: dict[tuple[int, str, str], int], company: int) -> int:
    return balances.get((company, CASH, USD), 0) + sum(
        balances.get((company, code, USD), 0) for code in NET_CASH_LIABILITIES
    )


def _rival_purchase(loaded: LoadedData, buyer_name: str, target_name: str, cash: int) -> None:
    """A rival buys a cash-rich target at its reservation, as buy-a-threat and 28.6 do: the
    buyer's net cash never rises at closing."""
    game = Game(loaded, _earning(fresh_game(loaded), target_name), cash=BIG)
    buyer, target = _id(game.state, buyer_name), _id(game.state, target_name)
    b, d = loaded.balance, loaded.game_data
    game.balances = {**game.balances, (target, CASH, USD): cash}
    price = deals.reservation_cents(game.state, target, game.balances, b, d)
    assert price >= cash
    assert valuation.fundamental_value_cents(game.state, target, game.balances, b, d) >= cash
    cap = valuation.market_cap_cents(game.state, target, game.balances, b, d)
    assert cap is None or cap >= cash
    game.balances = {**game.balances, (buyer, CASH, USD): price}
    before = _net_cash(game.balances, buyer)
    deal = Deal(1, buyer, target, price, 1.0, game.state.turn, mode="integrate")
    after = apply_entries(game.balances, deals.closing_entries(game.state, deal, game.balances, d))
    assert _net_cash(after, buyer) <= before
    assert after.get((buyer, GOODWILL, USD), 0) >= 0


def test_bank_of_america_pays_at_least_svbs_cash(loaded: LoadedData) -> None:
    _rival_purchase(loaded, "Bank of America", "Silicon Valley Bank", SVB_CASH)


def test_adyen_pays_at_least_american_expresss_cash(loaded: LoadedData) -> None:
    _rival_purchase(loaded, "Adyen", "American Express", AMEX_CASH)


def test_the_players_bid_below_adyens_cash_is_not_accepted(loaded: LoadedData) -> None:
    """F08's player bid: $4.37B for an Adyen holding $20B is refused; the price it accepts
    leaves the player no net cash gain."""
    from dataclasses import replace

    from tst.sim.state import with_person_state

    game = Game(loaded, _earning(fresh_game(loaded), "Adyen"), cash=BIG)
    adyen = _id(game.state, "Adyen")
    game.balances = {**game.balances, (adyen, CASH, USD): ADYEN_CASH}
    founder = game.state.founder_of(1)
    assert founder is not None
    ps = game.state.person_state(founder.id)
    game.state = with_person_state(game.state, replace(ps, energy=100))
    game.act(BidForCompany(founder.id, adyen, PLAYER_BID))
    assert not [d for d in game.state.deals if d.target_id == adyen]
    b, d = loaded.balance, loaded.game_data
    price = deals.reservation_cents(game.state, adyen, game.balances, b, d)
    assert price >= ADYEN_CASH
    before = _net_cash(game.balances, 1)
    deal = Deal(1, 1, adyen, price, 1.0, game.state.turn, mode="integrate")
    after = apply_entries(game.balances, deals.closing_entries(game.state, deal, game.balances, d))
    assert _net_cash(after, 1) <= before


def test_debt_and_deposits_count_against_net_cash(loaded: LoadedData) -> None:
    state = fresh_game(loaded)
    svb = _id(state, "Silicon Valley Bank")
    balances = {
        (svb, CASH, USD): 100,
        (svb, DEBT, USD): -30,
        (svb, "2310_deposits", USD): -50,
    }
    assert valuation.net_cash_cents(balances, svb) == 20
    assert valuation.net_cash_cents({(svb, DEBT, USD): -30}, svb) == 0


@settings(max_examples=200, deadline=None)
@given(price=st.integers(0, 10**14), equity=st.integers(-(10**14), 10**14))
def test_goodwill_is_never_negative(price: int, equity: int) -> None:
    goodwill = mf.goodwill_cents(price, equity)
    gain = mf.bargain_gain_cents(price, equity)
    assert goodwill >= 0 and gain >= 0
    assert goodwill - gain == price - equity  # the closing entry still balances
