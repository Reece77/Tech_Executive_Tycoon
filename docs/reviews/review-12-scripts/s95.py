import os
import sys, os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "backend"))
from tests.hidden import harness as h
from tst.sim.calendar import format_turn
D = Path(os.environ.get("R12_1995", "/tmp/r12/det/a"))
st, _ = h.read_state(D) if False else (None, None)
from tst.db.repository import open_session, save_path
from tst.db.state_io import load_state
with open_session(save_path(D, "g")) as s: st = load_state(s)
print("turn", st.turn, format_turn(st.turn))
with h.client_for(D) as c:
    for q in ("Google", "PayPal", "Salesforce", "Netscape", "Yahoo", "Facebook", "Tesla", "Zoom"):
        r = c.get("/api/saves/g/search", params={"q": q}).json()
        hits = [x["label"] for x in r["results"] if x["kind"] == "rival"]
        comp = [x for x in st.companies if x.name.startswith(q)]
        info = [(x.name, x.alive, getattr(x, "founded_turn", None), getattr(x, "entered_turn", None)) for x in comp]
        print(q, "search:", hits, "| state:", info)
    r = c.get("/api/saves/g/competitors").status_code
with h.client_for(D) as c:
    spec = c.get("/openapi.json").json()["paths"]
    for p in [p for p in spec if p.startswith("/api/saves/{save_id}/") and "get" in spec[p] and ("rival" in p or "competitor" in p or "world" in p or "palette" in p) and "{" not in p.replace("{save_id}","")]:
        t = c.get(p.replace("{save_id}", "g")).text
        print(p, "Facebook" in t, "Optimus" in t, "Google" in t)
    fb = next(x.id for x in st.companies if x.name == "Facebook")
    for p in (f"/api/saves/g/rivals/{fb}", f"/api/saves/g/competitors/{fb}"):
        r = c.get(p); print(p, r.status_code, r.text[:200])
