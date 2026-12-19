import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "backend"))
from pathlib import Path
from tests.hidden import harness as h
from tst.loader import load_all
from tests.conftest import DATA_DIR
from tst.sim.mna import valuation, deals
W=Path(os.environ.get("R12_WORK", "/tmp/r12/work"))
loaded=load_all(DATA_DIR)
state, bal = h.read_state(W/"base")
for name in ("Silicon Valley Bank","American Express","Bank of America","JPMorgan Chase","Allstate"):
    c=next((x for x in state.companies if x.name==name),None)
    if not c: print("none",name); continue
    rows={k[1]:v for k,v in bal.items() if k[0]==c.id and v}
    nc=valuation.net_cash_cents(bal,c.id)
    res=deals.reservation_cents(state,c.id,bal,loaded.balance,loaded.game_data)
    costs=deals.monthly_costs_cents(state,c.id,loaded.balance,loaded.game_data)
    print(name, c.id, "listed" if valuation.listed_from(c, loaded.game_data) else "", {k:v//100_000_000 for k,v in sorted(rows.items())}, "netcash $M",nc//100_000_000,"reservation $M",res//100_000_000,"costs/mo $M",costs//100_000_000, "staff", __import__('tst.sim.mna.integration',fromlist=['x']).staff_of(state,c.id))
