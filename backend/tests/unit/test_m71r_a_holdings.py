"""M71r-A sub-task 3 (review 12 #12, ruling 5): holdings and money. Each test reproduces one
finding on `main`'s code and passes with the fix.

- A10: a bargain gain is booked below the operating result (4930), not as revenue.
- A11: a save that still holds a stake in a company bought on an earlier month is paid at
  that deal's price, never written off.
- A12: a world group's purchase settles the player's stake and the founder's shares and
  delists the company, so no new holding opens in it.
- A38: every holder together is paid at most the price, and the founder can't buy more of a
  company than is on the market.
- A39: a carve-out buy-out pays the founder's shares in it at the buy-out price.
- A40: integration passes the target's brands, holdings and stakes to the acquirer; nothing
  is swept to a company that is gone.
- A44: an associate's carrying amount stops at 0, so its failure books no gain."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction

import pytest

from tests.helpers import fresh_game
from tests.unit.test_hiring_phases import Game
from tests.unit.test_m16_group_membership import _two_brands
from tst.loader import LoadedData
from tst.sim.errors import GroupRuleError, InvalidActionError
from tst.sim.finance.statements import NON_OPERATING
from tst.sim.founder.investing_models import PublicHolding
from tst.sim.founder.models import PERSONAL_CASH
from tst.sim.founder.shares import float_shares, trade
from tst.sim.founder.wealth import account_cents, shares_outstanding
from tst.sim.group.capital import BuyOutMinorities, BuyStake, CarveOut
from tst.sim.group.models import FULL_STAKE_BP, Ownership, Stake
from tst.sim.group.stakes import settle_gone, stakes_month
from tst.sim.ledger import (
    ASSOCIATES,
    CASH,
    DISPOSAL,
    FINANCIAL_INVESTMENTS,
    OTHER_INCOME,
    USD,
)
from tst.sim.mna import integration, valuation
from tst.sim.mna.models import Acquisition, Deal
from tst.sim.state import (
    GameState,
    owner_at,
    with_company,
    with_deal,
    with_ownership,
    with_public_holding,
    with_stake,
)
from tst.sim.world.models import RivalDeal

PRICE = 41_600_000_00
CARRYING = 350_000_00
SHARES = 1_000_000


def _id(state: GameState, name: str) -> int:
    return next(c.id for c in state.companies if c.name == name)


def _holder(loaded: LoadedData, name: str = "Dexcom") -> tuple[Game, int, int]:
    """The player's group holds 1% of `name` and the founder holds its shares."""
    game = Game(loaded, fresh_game(loaded))
    target = _id(game.state, name)
    founder = game.state.founder_of(1)
    assert founder is not None
    state = with_stake(
        game.state, Stake(0, 1, target, 100, CARRYING, CARRYING, game.state.turn - 12, "market")
    )
    game.state = with_public_holding(state, PublicHolding(founder.id, target, SHARES, 200_000_00))
    game.balances = {**game.balances, (1, FINANCIAL_INVESTMENTS, USD): CARRYING}
    return game, target, founder.id


def test_a_bargain_gain_is_below_the_operating_result() -> None:
    """A10: the gain goes to 4930 (test_mna_deals checks the entry), which the statements
    keep out of the operating result; 4900 would feed op_history, the margin and the cap."""
    assert DISPOSAL in NON_OPERATING
    assert OTHER_INCOME not in NON_OPERATING


def test_an_upgraded_save_is_paid_for_a_company_bought_months_ago(loaded: LoadedData) -> None:
    """A11: Dexcom was bought and folded in 5 months before this engine first plays the save;
    its stake and shares are paid at that deal's price, not written off."""
    game, dexcom, founder = _holder(loaded)
    turn = game.state.turn
    state = with_deal(
        game.state,
        replace(Deal(1, 2, dexcom, PRICE, 1.0, turn - 5), status="closed", resolved_turn=turn - 5),
    )
    state = with_company(state, replace(state.company(dexcom), failed_turn=turn - 5))
    before = account_cents(state, founder, PERSONAL_CASH)
    out, entries, logs = settle_gone(state, loaded.balance)
    (entry,) = entries
    assert entry.memo.endswith("stake paid")
    assert (CASH, PRICE // 100) in {(x.account, x.amount) for x in entry.lines}
    assert {log.template for log in logs} == {"stake_paid"}
    paid = SHARES * PRICE // shares_outstanding(state, dexcom, loaded.balance)
    assert account_cents(out, founder, PERSONAL_CASH) - before == paid


def _world_buys(game: Game, target: int, buyer_name: str = "Medtronic") -> int:
    """A world group (41.3) has bought `target` whole this month: the deal and its holding."""
    buyer = _id(game.state, buyer_name)
    turn = game.state.turn
    state = game.state.evolve(
        rival_deals=(RivalDeal(1, turn - 3, buyer, target, PRICE, "horizontal", "closed", turn),)
    )
    game.state = with_ownership(state, Ownership(0, target, buyer, turn, book_cents=PRICE))
    return buyer


def test_a_world_groups_purchase_settles_every_holding(loaded: LoadedData) -> None:
    """A12: Medtronic's world-group purchase of Dexcom keeps it alive; the player's 1% and the
    founder's shares are paid at the price, and Dexcom is no longer listed."""
    game, dexcom, founder = _holder(loaded)
    data = loaded.game_data
    assert valuation.is_listed(game.state, dexcom, data)
    _world_buys(game, dexcom)
    assert game.state.company(dexcom).alive
    assert not valuation.is_listed(game.state, dexcom, data)
    before = account_cents(game.state, founder, PERSONAL_CASH)
    out, entries, _ = settle_gone(game.state, loaded.balance)
    (entry,) = entries
    assert (CASH, PRICE // 100) in {(x.account, x.amount) for x in entry.lines}
    assert all(not s.is_open for s in out.stakes)
    assert all(h.shares == 0 for h in out.public_holdings)
    assert account_cents(out, founder, PERSONAL_CASH) > before
    # a month later nothing is paid twice, and no new holding can open at the old price
    _, again, _ = settle_gone(out, loaded.balance)
    assert again == ()
    game.state = out
    with pytest.raises(GroupRuleError):
        game.act(BuyStake(1, dexcom, 500))
    with pytest.raises(InvalidActionError):
        trade(out, founder, dexcom, "buy", 10, game.balances, loaded.balance, data)


def test_a_spun_off_company_is_not_settled_at_its_old_price(loaded: LoadedData) -> None:
    """A world deal settles holdings only while the holding it opened lasts."""
    game, dexcom, _ = _holder(loaded)
    _world_buys(game, dexcom)
    held = owner_at(game.state, dexcom)
    assert held is not None
    game.state = with_ownership(
        game.state, replace(held, to_turn=game.state.turn, end_reason="spun_off")
    )
    _, entries, _ = settle_gone(game.state, loaded.balance)
    assert entries == ()


def test_payouts_never_exceed_the_price(loaded: LoadedData) -> None:
    """A38: a stake of 100% and the founder's shares besides: together they are paid the price
    at most."""
    game, dexcom, founder = _holder(loaded)
    state = game.state
    (stake,) = state.stakes
    state = with_stake(state, replace(stake, stake_bp=FULL_STAKE_BP))
    state = with_deal(
        state,
        replace(
            Deal(1, 2, dexcom, PRICE, 1.0, state.turn), status="closed", resolved_turn=state.turn
        ),
    )
    before = account_cents(state, founder, PERSONAL_CASH)
    out, entries, _ = settle_gone(state, loaded.balance)
    group = sum(x.amount for e in entries for x in e.lines if x.account == CASH)
    personal = account_cents(out, founder, PERSONAL_CASH) - before
    assert group == PRICE and personal == 0
    assert group + personal <= PRICE


def test_the_founder_cannot_buy_more_than_the_float(loaded: LoadedData) -> None:
    """A38: the founder's shares of a listed rival stop at its shares on the market, less what
    the group's stakes hold."""
    game, dexcom, founder = _holder(loaded)
    b, data = loaded.balance, loaded.game_data
    free = float_shares(game.state, dexcom, b)
    outstanding = shares_outstanding(game.state, dexcom, b)
    assert free == outstanding - outstanding // 100  # the group's 1%
    with pytest.raises(InvalidActionError, match="on the market"):
        trade(game.state, founder, dexcom, "buy", free - SHARES + 1, game.balances, b, data)


def test_a_buy_out_pays_the_founders_shares(loaded: LoadedData) -> None:
    """A39: the founder bought shares of a carved-out brand; the buy-out pays them at its
    price per share instead of leaving them at cost, unsellable."""
    game, a, _ = _two_brands(loaded)
    game.act(CarveOut(1, a, 2_000))
    founder = game.state.founder_of(1)
    assert founder is not None
    floated = float_shares(game.state, a, loaded.balance)
    assert floated == 2_000_000  # the 20% listed
    holding = PublicHolding(founder.id, a, 100_000, 1_000_00)
    game.state = with_public_holding(game.state, holding)
    before = account_cents(game.state, founder.id, PERSONAL_CASH)
    cash = game.balances[(1, CASH, USD)]
    game.act(BuyOutMinorities(1, a))
    price = cash - game.balances[(1, CASH, USD)]
    assert not valuation.is_listed(game.state, a, loaded.game_data)
    held = next(h for h in game.state.public_holdings if h.company_id == a)
    assert held.shares == 0 and held.cost_cents == 0
    paid = round(Fraction(100_000 * price, floated))
    assert account_cents(game.state, founder.id, PERSONAL_CASH) - before == paid


def test_an_associates_losses_stop_at_zero(loaded: LoadedData) -> None:
    """A44 (IAS 28.38): a 30% associate carried at $100 takes no more than $100 of a loss,
    so its later failure books no gain."""
    game, dexcom, _ = _holder(loaded)
    (stake,) = game.state.stakes
    state = with_stake(game.state, replace(stake, stake_bp=3_000, carrying_cents=100_00))
    out, entries = stakes_month(
        state, game.balances, {dexcom: -10_000_000_00}, loaded.balance, loaded.game_data
    )
    (entry,) = entries
    assert (ASSOCIATES, -100_00) in {(x.account, x.amount) for x in entry.lines}
    assert out.stakes[0].carrying_cents == 0
    failed = with_company(out, replace(out.company(dexcom), failed_turn=out.turn))
    _, gone, _ = settle_gone(failed, loaded.balance)
    assert gone == ()  # nothing carried, nothing written off, no gain


def test_integration_passes_the_targets_holdings_on(loaded: LoadedData) -> None:
    """A40: a rival folds in a company that owns a brand and a stake; the acquirer owns them
    after, and the brand's sweeps never go to the company that is gone."""
    game = Game(loaded, fresh_game(loaded))
    state = game.state
    acquirer, target, brand, held = (
        _id(state, n) for n in ("Medtronic", "Dexcom", "Evernote", "GitHub")
    )
    turn = state.turn
    state = with_company(state, replace(state.company(brand), parent_id=target))
    state = with_ownership(
        state, Ownership(0, brand, target, turn - 6, book_cents=5_000_00, equity_cents=-5_000_00)
    )
    state = with_stake(state, Stake(0, target, held, 1_000, 9_00, 9_00, turn - 6, "market"))
    acquisition = Acquisition(1, acquirer, target, "integrate", turn, PRICE)
    out, _, _, _ = integration.integrate(
        state, acquisition, game.rng, game.balances, loaded.balance, loaded.game_data
    )
    assert not out.company(target).alive
    assert out.company(brand).parent_id == acquirer
    now = owner_at(out, brand)
    assert now is not None and now.owner_id == acquirer and now.common_control
    old = next(o for o in out.ownerships if o.owner_id == target)
    assert (old.to_turn, old.end_reason) == (turn, "transferred")
    (stake,) = out.stakes
    assert stake.owner_id == acquirer and stake.is_open


def test_no_sweep_goes_to_a_company_that_is_gone(loaded: LoadedData) -> None:
    """A40: a brand left on a dead parent (a save from before the fix) sweeps nothing."""
    game = Game(loaded, fresh_game(loaded))
    game.turn()  # sweeps start the month after a closing
    state = game.state
    parent, brand = _id(state, "Dexcom"), _id(state, "Evernote")
    state = with_company(state, replace(state.company(brand), parent_id=parent))
    state = with_company(state, replace(state.company(parent), failed_turn=state.turn - 2))
    balances = {**game.balances, (brand, CASH, USD): PRICE}
    sweeps = integration._sweeps(state, balances, loaded.balance, loaded.game_data)
    assert not [e for e in sweeps if e.entity_id in (brand, parent)]
