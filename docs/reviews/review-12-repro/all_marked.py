import importlib, pkgutil, dataclasses, inspect, tst
from tst.sim.hidden import hidden_names
from tests.hidden import harness as h
reach = {(c, n) for c, n in h.hidden_fields()}
reach_cls = set(h.state_types())
found=set()
for m in pkgutil.walk_packages(tst.__path__, "tst."):
    if "desktop" in m.name or m.name.endswith("__main__"): continue
    try: mod = importlib.import_module(m.name)
    except Exception as e: print("skip", m.name, e); continue
    for name, obj in vars(mod).items():
        if inspect.isclass(obj) and dataclasses.is_dataclass(obj) and obj.__module__ == mod.__name__:
            for n in hidden_names(obj):
                found.add((obj, n))
print("marked anywhere", len(found), "reachable", len(reach))
for c, n in sorted(found - reach, key=lambda x: (x[0].__module__, x[0].__name__, x[1])):
    print("UNREACHED", c.__module__, c.__qualname__, n)
