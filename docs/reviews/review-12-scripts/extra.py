"""Paired checks the harness doesn't make (review 12)."""
import os
import json, pickle, sys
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
pl = pickle.load(open(W/"planted.pkl","rb"))
base = json.load(open(W/"shown.json"))
which = sys.argv[1]

def shift_person(s, pid, pa_delta=0.0, skill_delta=0.0):
    p = s.person(pid)
    new = p
    if pa_delta: new = replace(new, potential_ability=p.potential_ability + pa_delta)
    if skill_delta:
        new = replace(new, skills=replace(p.skills, items=tuple((k, v + (skill_delta if v + skill_delta <= 20 else -skill_delta)) for k, v in p.skills.items)))
    deltas = {PA_KEY: pa_delta} if pa_delta else {}
    if skill_delta:
        for (k, v), (_, v2) in zip(p.skills.items, new.skills.items): deltas[k] = v2 - v
    s = with_person(s, new)
    for rv in [r for r in s.reveals if r.person_id == pid]:
        attrs = []
        for k, rec in rv.attributes:
            d = deltas.get(k, 0.0)
            if d and rec.hw > 0: rec = replace(rec, offset=rec.offset + d / rec.hw)
            attrs.append((k, rec))
        s = with_reveal(s, replace(rv, attributes=tuple(attrs)))
    return s

def tag(s):
    p = s.person(pl.b)
    return with_person(s, replace(p, tags=tuple(sorted({*p.tags, "credit_taker", "job_hopper"}))))

changes = {
  "cand_pa": lambda s: shift_person(s, pl.hire, pa_delta=25.0),
  "cand_skills": lambda s: shift_person(s, pl.hire, skill_delta=3.0),
  "poach_pa": lambda s: shift_person(s, pl.poach, pa_delta=25.0),
  "emp_tags": tag,
}
with h.copy_of(W/"base", W/f"x_{which}") as folder:
    st,_ = h.read_state(folder)
    print("tags before", st.person(pl.b).tags, "hire PA", st.person(pl.hire).potential_ability)
    h.write_variant(folder, changes[which])
    got = h.shown(folder, loaded, pl)
d = h.differences(base, got)
print(which, len(d))
for k in d[:15]:
    a, b = base.get(k, ""), got.get(k, "")
    i = next((i for i,(x,y) in enumerate(zip(a,b)) if x!=y), min(len(a),len(b)))
    print("  ", k[:110]); print("     base:", a[max(0,i-200):i+120].replace("\n","|")); print("     vary:", b[max(0,i-200):i+120].replace("\n","|"))
