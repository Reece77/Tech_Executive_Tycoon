"""A leak written at month end (an inbox line with person a's true potential)."""
import os
import json, sys, shutil
from dataclasses import replace
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "backend"))
from tests.hidden import harness as h
from tst.loader import load_all
from tests.conftest import DATA_DIR
from tst.db import repository
from tst.sim.log import inbox_item
W = Path(os.environ.get("R12_WORK", "/tmp/r12/work"))
loaded = load_all(DATA_DIR)
real = repository.advance_turn
PID = {}
def leaky(state, *a, **k):
    r = real(state, *a, **k)
    pid = PID["a"]
    item = inbox_item(r.new_state.turn, r.new_state.player.id, "deal_update", title="Planted", detail=f"potential {r.new_state.person(pid).potential_ability!r}")
    return replace(r, log_items=(*r.log_items, item))
repository.advance_turn = leaky
folder = W/"me_base"
if folder.exists(): shutil.rmtree(folder)
folder.mkdir()
orig_plant = h.plant
def plant(s, l):
    s, p = orig_plant(s, l); PID["a"] = p.a; return s, p
h.plant = plant
pl = h.build_base(folder, loaded)
repository.advance_turn = real
with h.copy_of(folder, W/"me_ref") as ref:
    base = h.shown(ref, loaded, pl)
print("leak in inbox:", [k for k, v in base.items() if "potential 1" in v or "potential " in v][:3])
arm = next(a for a in h.arms() if a.id == "Person.potential_ability")
with h.copy_of(folder, W/"me_arm") as f:
    def big(s):
        from tst.sim.state import with_person
        p = s.person(pl.a); return with_person(s, replace(p, potential_ability=p.potential_ability + 0.5))
    h.write_variant(f, big)
    got = h.shown(f, loaded, pl)
print("differences:", h.differences(base, got))
