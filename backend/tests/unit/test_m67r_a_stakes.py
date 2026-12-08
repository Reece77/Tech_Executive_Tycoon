"""M67r-A sub-task 2 (review 11 #11, F09): every holding in a company is settled when the
company goes. Bought: a group `Stake`, the founder's `PublicHolding` and their spin-off
`PersonalStake` are paid at the deal's price, with the gain or loss, as angel stakes are.
Failed: each is written off. The reproductions: the player's 1% of Dexcom when Medtronic buys
it for $41.6M (F09), the founder's shares in it, and a listed rival's bankruptcy."""

from __future__ import annotations

from dataclasses import replace

from tests.helpers import fresh_game
from tests.unit.test_hiring_phases import Game
from tst.loader import LoadedData
from tst.sim.founder.investing_models import PublicHolding
from tst.sim.founder.models import GAINS, LOSSES, PERSONAL_CASH, PUBLIC_SHARES
from tst.sim.founder.wealth import account_cents
from tst.sim.group.models import PersonalStake, Stake
from tst.sim.group.stakes import settle_gone
from tst.sim.ledger import CASH, DISPOSAL, FINANCIAL_INVESTMENTS, USD, apply_entries
from tst.sim.mna.models import Deal
from tst.sim.state import GameState, with_company, with_deal, with_public_holding, with_stake

PRICE = 41_600_000_00  # F09: Medtronic pays $41.6M for Dexcom
COST = 300_000_00  # what the player's 1% cost
CARRYING = 350_000_00  # its carrying amount at the last December
HOLDING_COST = 200_000_00
SHARES = 1_000_000


def _id(state: GameState, name: str) -> int:
    return next(c.id for c in state.companies if c.name == name)


def _held(loaded: LoadedData) -> tuple[Game, int, int]:
    """The player's group holds 1% of Dexcom; the founder holds Dexcom shares in their own
    name and spin-off shares of it."""
    game = Game(loaded, fresh_game(loaded))
    dexcom = _id(game.state, "Dexcom")
    founder = game.state.founder_of(1)
    assert founder is not None
    state = with_stake(
        game.state, Stake(0, 1, dexcom, 100, COST, CARRYING, game.state.turn - 12, "market")
    )
    state = with_public_holding(state, PublicHolding(founder.id, dexcom, SHARES, HOLDING_COST))
    state = state.evolve(personal_stakes=(PersonalStake(founder.id, dexcom, 50, state.turn - 6),))
    game.state = state
    game.balances = {**game.balances, (1, FINANCIAL_INVESTMENTS, USD): CARRYING}
    return game, dexcom, founder.id


def test_medtronic_buying_dexcom_pays_the_players_stake(loaded: LoadedData) -> None:
    """F09's reproduction, through a whole month: the deal closes in phase 7 and the stake
    is paid then; nothing stays open at cost."""
    game, dexcom, founder = _held(loaded)
    medtronic = _id(game.state, "Medtronic")
    turn = game.state.turn
    game.balances = {**game.balances, (medtronic, CASH, USD): 10 * PRICE}
    game.state = with_deal(
        game.state,
        Deal(1, medtronic, dexcom, PRICE, 1.0, turn, close_turn=turn + 1, mode="integrate"),
    )
    cash = game.balances.get((1, CASH, USD), 0)
    personal = account_cents(game.state, founder, PERSONAL_CASH)
    game.turn()
    stake = next(x for x in game.state.stakes if x.company_id == dexcom)
    assert stake.to_turn == turn and stake.carrying_cents == 0
    assert game.balances.get((1, FINANCIAL_INVESTMENTS, USD), 0) == 0
    proceeds = PRICE // 100
    entry = next(e for e in game.results[-1].ledger_entries if "stake paid" in e.memo)
    assert {(x.account, x.amount) for x in entry.lines} == {
        (CASH, proceeds),
        (FINANCIAL_INVESTMENTS, -CARRYING),
        (DISPOSAL, CARRYING - proceeds),
    }
    assert game.balances.get((1, CASH, USD), 0) != cash  # the month moved it, the stake too
    holding = next(h for h in game.state.public_holdings if h.company_id == dexcom)
    assert holding.shares == 0 and holding.cost_cents == 0
    assert not game.state.personal_stakes
    assert account_cents(game.state, founder, PERSONAL_CASH) > personal


def test_the_founders_shares_are_paid_at_the_deal_price(loaded: LoadedData) -> None:
    game, dexcom, founder = _held(loaded)
    state = with_deal(
        game.state,
        replace(
            Deal(1, 2, dexcom, PRICE, 1.0, game.state.turn),
            status="closed",
            resolved_turn=game.state.turn,
        ),
    )
    before = account_cents(state, founder, PERSONAL_CASH)
    gains = account_cents(state, founder, GAINS)
    losses = account_cents(state, founder, LOSSES)
    out, entries, logs = settle_gone(state, loaded.balance)
    rival_shares = loaded.balance.personal.rival_shares
    holding_proceeds = SHARES * PRICE // rival_shares
    personal_proceeds = PRICE * 50 // 10_000
    assert account_cents(out, founder, PERSONAL_CASH) - before == (
        holding_proceeds + personal_proceeds
    )
    assert (
        account_cents(out, founder, PUBLIC_SHARES)
        == account_cents(state, founder, PUBLIC_SHARES) - HOLDING_COST
    )
    # the holding sold below its cost (a loss); the spin-off shares had no cost (a gain);
    # the personal book carries credits negative
    assert account_cents(out, founder, GAINS) - gains == -personal_proceeds
    assert account_cents(out, founder, LOSSES) - losses == HOLDING_COST - holding_proceeds
    assert len(entries) == 1 and len(logs) == 3
    after = apply_entries({}, entries)
    assert sum(after.values()) == 0  # the group entry balances


def test_a_listed_rivals_bankruptcy_writes_every_holding_off(loaded: LoadedData) -> None:
    game, dexcom, founder = _held(loaded)
    state = with_company(
        game.state, replace(game.state.company(dexcom), failed_turn=game.state.turn)
    )
    losses = account_cents(state, founder, LOSSES)
    out, entries, _ = settle_gone(state, loaded.balance)
    (entry,) = entries
    assert {(x.account, x.amount) for x in entry.lines} == {
        (FINANCIAL_INVESTMENTS, -CARRYING),
        (DISPOSAL, CARRYING),
    }
    assert all(not x.is_open for x in out.stakes)
    assert account_cents(out, founder, LOSSES) - losses == HOLDING_COST
    assert not out.personal_stakes
    assert all(h.shares == 0 for h in out.public_holdings)
    _, more, logs = settle_gone(out, loaded.balance)
    assert more == () and logs == ()  # settled once


def test_nothing_settles_for_a_company_still_trading(loaded: LoadedData) -> None:
    game, _, _ = _held(loaded)
    out, entries, logs = settle_gone(game.state, loaded.balance)
    assert out == game.state and entries == () and logs == ()
