"""Every harness arm with a LARGE step (paired-state, review 12). Usage: bigarms.py K N"""
import os
import dataclasses, json, pickle, sys, time
from dataclasses import replace
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "backend"))
from tests.hidden import harness as h
from tst.loader import load_all
from tests.conftest import DATA_DIR
from tst.sim.people.models import PA_KEY
from tst.sim.state import with_person, with_reveal
W = Path(os.environ.get("R12_WORK", "/tmp/r12/work"))
loaded = load_all(DATA_DIR)
planted = pickle.load(open(W/"planted.pkl","rb"))
base_shown = json.load(open(W/"shown.json"))
K, N = int(sys.argv[1]), int(sys.argv[2])

def big(value, arm, loaded):
    name = arm.field
    if name in ("ambitions", "archetype"):
        return h.vary.__wrapped__(value, arm, loaded)
    if isinstance(value, bool): return not value
    if isinstance(value, int):
        if name.endswith("_turn"): return value + 13
        return value * 2 + 7
    if isinstance(value, float):
        if 0.0 <= value <= 1.0: return 1.0 - value if abs(value-0.5) > 0.05 else value + 0.3
        if 1.0 < value <= 20.0: return value + 4.0 if value < 14 else value - 4.0
        return value * 1.5 + 1.0
    if value is None and name.endswith("_turn"): return h.LATE + 40
    if isinstance(value, str): return value + "_x"
    if isinstance(value, tuple): return tuple(big(v, arm, loaded) for v in value)
    if dataclasses.is_dataclass(value) and hasattr(value, "items"):
        return replace(value, items=tuple((k, v + 4.0 if v < 14 else v - 4.0) for k, v in value.items))
    return h.vary.__wrapped__(value, arm, loaded)

orig = h.vary
def wrapped(v, a, l): return big(v, a, l)
wrapped.__wrapped__ = orig
h.vary = wrapped

def pa_arm(s):
    p = s.person(planted.a); delta = 30.0 if p.potential_ability < 150 else -30.0
    s = with_person(s, replace(p, potential_ability=p.potential_ability + delta))
    for rv in [r for r in s.reveals if r.person_id == planted.a]:
        rec = rv.record(PA_KEY)
        moved = replace(rec, offset=rec.offset + delta / rec.hw) if rec.hw > 0 else rec
        s = with_reveal(s, replace(rv, attributes=tuple((k, moved if k == PA_KEY else r) for k, r in rv.attributes)))
    return s

arms = h.arms()
out = {}
for i, arm in enumerate(arms):
    if i % N != K: continue
    t = time.time()
    with h.copy_of(W/"base", W/f"arm{K}") as folder:
        try:
            if arm.id == "Person.potential_ability":
                h.write_variant(folder, pa_arm); ok = True
            elif arm.id == "Person.personality":
                ok = h.varied(folder, arm, planted, loaded)  # _vary_trait: 2 points + offsets
            else:
                ok = h.varied(folder, arm, planted, loaded)
        except Exception as e:
            out[arm.id] = f"vary failed {type(e).__name__} {e}"[:300]; continue
        got = h.shown(folder, loaded, planted)
    d = h.differences(base_shown, got)
    out[arm.id] = {"ok": ok, "diff": d, "detail": {k: [base_shown.get(k, ""), got.get(k, "")] for k in d[:12]}}
    print(arm.id, len(d), round(time.time()-t), flush=True)
json.dump(out, open(W/f"big{K}.json", "w"))
