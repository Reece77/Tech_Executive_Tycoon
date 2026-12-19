import os
import json, pickle, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "backend"))
from tests.hidden import harness as h
from tst.loader import load_all
from tests.conftest import DATA_DIR
from tst.db.repository import save_path, write_session
from tst.db.models import PersonTagRow
W = Path(os.environ.get("R12_WORK", "/tmp/r12/work"))
loaded = load_all(DATA_DIR); pl = pickle.load(open(W/"planted.pkl","rb")); base = json.load(open(W/"shown.json"))
with h.copy_of(W/"base", W/"x_tags") as folder:
    with write_session(save_path(folder, h.SLUG)) as s:
        for i, t in enumerate(("credit_taker", "job_hopper", "toxic_high_performer")):
            s.add(PersonTagRow(person_id=pl.b, tag=t, position=10 + i))
    st,_ = h.read_state(folder); print("tags now", st.person(pl.b).tags)
    got = h.shown(folder, loaded, pl)
d = h.differences(base, got); print("diffs", len(d))
for k in d[:15]:
    a, b = base.get(k, ""), got.get(k, "")
    i = next((i for i,(x,y) in enumerate(zip(a,b)) if x!=y), min(len(a),len(b)))
    print("  ", k[:110]); print("     base:", a[max(0,i-200):i+150].replace("\n","|")); print("     vary:", b[max(0,i-200):i+150].replace("\n","|"))
