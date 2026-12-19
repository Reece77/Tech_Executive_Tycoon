import re, os
os.environ.setdefault("TST_ALLOWED_HOSTS","testserver")
from tst.api.app import create_app
spec = create_app().openapi()
known = {"save_id","slug","person_id","company_id","rival_id","product_id","category","metric"}
tot=skip=0; skipped=[]; qp=[]
for path, ops in sorted(spec["paths"].items()):
    if "get" not in ops or not path.startswith("/api/saves/{save_id}"): continue
    tot+=1
    ps = set(re.findall(r"{(\w+)}", path))
    if ps - known: skip+=1; skipped.append((path, sorted(ps-known)))
    q=[p["name"] for p in ops["get"].get("parameters",[]) if p.get("in")=="query"]
    if q: qp.append((path,q))
print("GET save routes", tot, "skipped (param not filled)", skip)
from collections import Counter
print(Counter(p for _,ps in skipped for p in ps).most_common())
for s in skipped: print(" ", s[0])
print("routes with query params (never varied by harness):", len(qp))
for p,q in qp: print(" ", p, q)
