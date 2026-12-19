"""Probe: a save from before M67r-A whose stake's company was bought (integrated) months ago:
the first month on the new engine writes the stake off as a failure instead of paying it."""
import sys
from dataclasses import replace
from pathlib import Path
sys.path.insert(0, ".")
from tests.helpers import fresh_game
from tst.loader import load_all
from tst.sim.group.models import Stake
from tst.sim.group.stakes import settle_gone
from tst.sim.mna.models import Deal
from tst.sim.state import with_company, with_deal, with_stake

loaded = load_all(Path("data"))
state = fresh_game(loaded)
dexcom = next(c.id for c in state.companies if c.name == "Dexcom")
medtronic = next(c.id for c in state.companies if c.name == "Medtronic")
turn = state.turn
state = with_stake(state, Stake(0, 1, dexcom, 100, 300_000_00, 350_000_00, turn - 24, "market"))
# Medtronic bought and integrated Dexcom three months ago, under the old engine
state = with_deal(state, replace(Deal(1, medtronic, dexcom, 41_600_000_00, 1.0, turn - 4),
                                 status="closed", resolved_turn=turn - 3, mode="integrate"))
state = with_company(state, replace(state.company(dexcom), failed_turn=turn - 3))
out, entries, logs = settle_gone(state, loaded.balance)
for e in entries:
    print(e.memo, [(l.account, l.amount / 100) for l in e.lines])
print([ (l.template if hasattr(l,'template') else l) for l in logs])
