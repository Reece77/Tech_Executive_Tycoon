import os
import json, pickle, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "backend"))
from tests.hidden import harness as h
W = Path(os.environ.get("R12_WORK", "/tmp/r12/work"))
pl = pickle.load(open(W/"planted.pkl","rb"))
def run(folder):
    st,_ = h.read_state(folder)
    names = [st.person(pl.b).last_name, st.person(pl.a).last_name, "Dell", "poach", "approach", "SAP"]
    out = {}
    with h.client_for(folder) as c:
        for q in names + ["a", "e"]:
            r = c.get(f"/api/saves/h/search", params={"q": q, "limit": 50})
            out[q] = r.text
        out["palette"] = c.get("/api/saves/h/palette").text if any(p=="/api/saves/{save_id}/palette" for p in c.get("/openapi.json").json()["paths"]) else ""
    return out
with h.copy_of(W/"base", W/"s1") as f: a = run(f)
with h.copy_of(W/"base", W/"s2") as f:
    h.write_variant(f, lambda s: h._without_untold(s, pl)); b = run(f)
print([k for k in a if a[k] != b[k]])
print({k: json.loads(v)["total"] if v.startswith("{") and "total" in v else len(v) for k, v in a.items()})
