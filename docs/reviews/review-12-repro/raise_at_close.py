"""Probe: a distressed rival startup raises a funding round in the month the player's bid
closes; the player receives that cash at a price fixed before it (net cash gain)."""
import sys, time
from dataclasses import replace
sys.path.insert(0, ".")
from tests.helpers import fresh_game
from tests.unit.test_hiring_phases import Game
from tst.loader import load_all
from pathlib import Path; DATA_DIR = Path("data")
from tst.sim.ledger import CASH, USD
from tst.sim.mna import deals, valuation
from tst.sim.mna.deals import BidForCompany
from tst.sim.state import with_company, with_person_state

loaded = load_all(DATA_DIR)
b, d = loaded.balance, loaded.game_data
seed = int(sys.argv[1]) if len(sys.argv) > 1 else 3
game = Game(loaded, fresh_game(loaded, seed=seed), cash=10**12)
t0 = time.time()
for _ in range(int(sys.argv[2]) if len(sys.argv) > 2 else 18):
    game.turn()
print("turn", game.state.turn, "secs", round(time.time() - t0))
startups = [c for c in game.state.rivals() if c.is_startup and c.alive and c.parent_id is None]
print("startups", len(startups))
founder = game.state.founder_of(1)
hits = 0
for c in startups:
    base_state, base_bal = game.state, dict(game.balances)
    # make it short of cash: one month of costs, no raise this quarter yet
    from tst.sim.rivals.decisions import monthly_cost_cents
    cost = monthly_cost_cents(game.state, c.id, b, d)
    if cost <= 0:
        continue
    game.balances[(c.id, CASH, USD)] = cost
    game.state = with_company(game.state, replace(c, last_raise_turn=None))
    ps = game.state.person_state(founder.id)
    game.state = with_person_state(game.state, replace(ps, energy=100))
    price = deals.reservation_cents(game.state, c.id, game.balances, b, d)
    net_cash = valuation.net_cash_cents(game.balances, c.id)
    try:
        game.act(BidForCompany(founder.id, c.id, price))
    except Exception as e:  # noqa
        print(c.name, "bid refused", e)
        game.state, game.balances = base_state, base_bal
        continue
    deal = deals.open_deal(game.state, c.id)
    if deal is None:
        game.state, game.balances = base_state, base_bal
        continue
    before = game.cash
    r = game.turn()
    raised = [e for e in r.ledger_entries if e.entity_id == c.id and e.memo == "Funding round"]
    acq = [e for e in r.ledger_entries if e.entity_id == 1 and e.memo.startswith("Acquisition of")]
    if acq:
        recv = sum(l.amount for e in acq for l in e.lines if l.account == CASH)
        cash_in = sum(l.amount for e in acq for l in e.lines if l.account == CASH and l.amount > 0)
        print(f"{c.name}: price {price/100:,.0f} net cash at bid {net_cash/100:,.0f} "
              f"raised same month {[sum(l.amount for l in e.lines if l.amount>0)/100 for e in raised]} "
              f"closing cash lines net {recv/100:,.0f} (cash received {cash_in/100:,.0f})")
        if raised:
            hits += 1
    game.state, game.balances = base_state, base_bal
print("hits", hits)
