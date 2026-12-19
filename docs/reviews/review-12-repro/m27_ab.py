"""A/B of M27 40.10 T1's arms (spread, steady_regions) on chosen seeds, with M68's
mentoring keys and contract spread toggled back to M67's. Read-only experiment."""
import sys, time, dataclasses
from concurrent.futures import ProcessPoolExecutor

CONFIGS = {
    "main": {},
    "m67_mentoring": {"mentoring": {"q_mid": 2.0, "q_span": 8.0, "r_span": 20.0}},
    "m67_spread": {"careers.contract": {"spread": 0.10}},
    "no_step_mentoring": "NO_MENTORING",
    "m67_both": {"mentoring": {"q_mid": 2.0, "q_span": 8.0, "r_span": 20.0}, "careers.contract": {"spread": 0.10}},
}

def patched(cfg):
    from tst.balance import report
    ld = report._loaded("data")
    if not isinstance(cfg, dict) or not cfg:
        return ld
    b = ld.balance
    for path, upd in cfg.items():
        parts = path.split(".")
        objs = [b]
        for p in parts:
            objs.append(getattr(objs[-1], p))
        new = objs[-1].model_copy(update=upd)
        for p, parent in zip(reversed(parts), reversed(objs[:-1])):
            new = parent.model_copy(update={p: new})
        b = new
    return dataclasses.replace(ld, balance=b)

def job(arg):
    name, seed = arg
    cfg = CONFIGS[name]
    from tst.balance import m8, m27, report, sensible
    ld = patched(cfg)
    m8._loaded = lambda _d: ld
    t = time.time()
    base = m8.steady_at_stage_3(seed)
    if base is None:
        return name, seed, None, None, 0
    if cfg == "NO_MENTORING":
        base.notes[sensible.NO_MENTORING] = 1
    sp = m27._arm(base, "spread").arr
    st = m27._arm(base, "steady_regions").arr
    return name, seed, sp, st, time.time() - t

if __name__ == "__main__":
    names = sys.argv[1].split(",")
    seeds = [int(x) for x in sys.argv[2].split(",")]
    jobs = [(n, s) for n in names for s in seeds]
    with ProcessPoolExecutor(int(sys.argv[3]) if len(sys.argv) > 3 else 4) as pool:
        for name, seed, sp, st, dt in pool.map(job, jobs):
            r = sp / st if sp and st else None
            print(f"{name:20s} seed {seed:2d} spread {sp} steady {st} ratio {r} ({dt:.0f}s)", flush=True)
