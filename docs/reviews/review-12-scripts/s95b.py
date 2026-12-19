import os
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "backend"))
from tests.hidden import harness as h
D = Path(os.environ.get("R12_1995", "/tmp/r12/det/a"))
with h.client_for(D) as c:
    rows = c.get("/api/saves/g/rivals").json()
    rows = rows if isinstance(rows, list) else rows.get("rivals", rows.get("items", []))
    for r in rows:
        if r.get("name") in ("Facebook", "Google", "Tesla Optimus", "PayPal", "Salesforce"):
            print(json.dumps({k: r[k] for k in list(r)[:12]}))
    print(len(rows), "rivals listed")
