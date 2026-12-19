"""Probe: a private target's counter, shown months ago, is accepted after the target's net cash
has grown past it: the player buys below net cash and gains cash at closing."""
import sys
from dataclasses import replace
from pathlib import Path
sys.path.insert(0, ".")
from tests.helpers import fresh_game
from tests.unit.test_hiring_phases import Game
from tst.loader import load_all
from tst.sim.ledger import CASH, USD, apply_entries
from tst.sim.mna import deals, valuation
from tst.sim.mna.deals import BidForCompany
from tst.sim.state import with_person_state, target_file

loaded = load_all(Path("data"))
b, d = loaded.balance, loaded.game_data
game = Game(loaded, fresh_game(loaded), cash=10**13)
founder = game.state.founder_of(1)
def energy():
    ps = game.state.person_state(founder.id)
    game.state = with_person_state(game.state, replace(ps, energy=100))
# a private incumbent target
for c in game.state.rivals():
    if c.alive and c.parent_id is None and not valuation.is_listed(game.state, c.id, d):
        res = deals.reservation_cents(game.state, c.id, game.balances, b, d)
        if res > 10_000_000_00:
            target = c
            break
res = deals.reservation_cents(game.state, target.id, game.balances, b, d)
print(target.name, "reservation", res / 100)
energy()
game.act(BidForCompany(founder.id, target.id, res // 2, mode="brand"))  # a low bid: countered
f = target_file(game.state, 1, target.id)
print("counter shown", f.counter_cents / 100, "rounds", f.rounds)
# months later the target holds far more cash (e.g. a funding round or a profitable year)
extra = 5 * f.counter_cents
game.balances[(target.id, CASH, USD)] = game.balances.get((target.id, CASH, USD), 0) + extra
now_res = deals.reservation_cents(game.state, target.id, game.balances, b, d)
net = valuation.net_cash_cents(game.balances, target.id)
print("net cash now", net / 100, "reservation now", now_res / 100)
energy()
before = game.cash
game.act(BidForCompany(founder.id, target.id, f.counter_cents, mode="brand"))
deal = deals.open_deal(game.state, target.id)
print("deal at", deal.price_cents / 100 if deal else None, "status", deal.status if deal else None)
entries = deals.closing_entries(game.state, deal, game.balances, d)
after = apply_entries(game.balances, entries)
print("player cash change at closing", (after[(1, CASH, USD)] - game.balances[(1, CASH, USD)]) / 100)
for e in entries:
    print(e.entity_id, e.memo, [(l.account, l.amount / 100) for l in e.lines])
from tst.sim.markets_public.value import margin_of
op_before = game.state.player.op_history[-3:]
r = game.turn()
p = game.state.player
print("player op_history (last 3) before", [x / 100 for x in op_before], "after", [x / 100 for x in p.op_history[-3:]])
print("mrr last", p.mrr_history[-1] / 100 if p.mrr_history else None)
print("gain lines in turn", [(e.memo, [(l.account, l.amount/100) for l in e.lines if l.account.startswith('4900')]) for e in r.ledger_entries if e.entity_id == 1 and e.memo.startswith('Acquisition')])
