"""Build the harness's planted base save once, and its shown snapshot, into r12/work."""
import os
import json, pickle, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "backend"))
from tests.hidden import harness as h
from tst.loader import load_all
from tests.conftest import DATA_DIR
W = Path(os.environ.get("R12_WORK", "/tmp/r12/work"))
W.mkdir(exist_ok=True)
loaded = load_all(DATA_DIR)
t=time.time()
base = W/"base"
if not base.exists():
    base.mkdir()
    planted = h.build_base(base, loaded)
    pickle.dump(planted, open(W/"planted.pkl","wb"))
planted = pickle.load(open(W/"planted.pkl","rb"))
print("built", time.time()-t, planted)
with h.copy_of(base, W/"ref") as ref:
    shown = h.shown(ref, loaded, planted)
json.dump(shown, open(W/"shown.json","w"))
print("shown", len(shown), time.time()-t)
