"""Planted leaks against the generic harness (review 12)."""
import os
import json, pickle, sys, dataclasses
from dataclasses import replace
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "backend"))
from tests.hidden import harness as h
from tst.loader import load_all
from tests.conftest import DATA_DIR
from tst.sim.state import with_person
W = Path(os.environ.get("R12_WORK", "/tmp/r12/work"))
loaded = load_all(DATA_DIR); pl = pickle.load(open(W/"planted.pkl","rb"))
arm = next(a for a in h.arms() if a.id == "Person.potential_ability")
real_app = h.create_app

def leaky_app(folder_holder):
    def make():
        app = real_app()
        @app.get("/api/saves/{save_id}/leak-exact")
        def exact(save_id: str):
            st,_ = h.read_state(folder_holder[0]); return {"x": st.person(pl.a).potential_ability}
        @app.get("/api/saves/{save_id}/leak-band")
        def band(save_id: str):  # a coarse label, like "high potential"
            st,_ = h.read_state(folder_holder[0]); return {"x": round(st.person(pl.a).potential_ability / 10)}
        @app.get("/api/saves/{save_id}/leak-deep/{item_id}")
        def deep(save_id: str, item_id: int):
            st,_ = h.read_state(folder_holder[0]); return {"x": st.person(pl.a).potential_ability}
        return app
    return make

holder = [None]
h.create_app = leaky_app(holder)
res = {}
with h.copy_of(W/"base", W/"p1") as folder:
    holder[0] = folder
    before = h.crawl_only(folder, pl)
    print("deep route crawled?", any("leak-deep" in k for k in before))
    assert h.varied(folder, arm, pl, loaded)
    after = h.crawl_only(folder, pl)
    res["harness step (0.1%)"] = h.differences(before, after)
with h.copy_of(W/"base", W/"p2") as folder:
    holder[0] = folder
    before = h.crawl_only(folder, pl)
    def big(s):
        p = s.person(pl.a); return with_person(s, replace(p, potential_ability=p.potential_ability + 30))
    h.write_variant(folder, big)
    after = h.crawl_only(folder, pl)
    res["+30 PA"] = h.differences(before, after)
h.create_app = real_app
print(json.dumps(res, indent=1))
