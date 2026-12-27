"""Import first: patches balance.yaml values from TST_OV="a.b.c=val;..." (scratch tool)."""
import os, yaml
import tst.loader as L
OV=[x for x in os.environ.get("TST_OV","").split(";") if x]
_o=L._read
def patched(path):
    d,raw=_o(path)
    for x in OV:
        k,v=x.split("=",1); f="balance.yaml"
        if ":" in k: f,k=k.split(":",1)
        if path.name!=f: continue
        ks=k.split("."); n=d
        for a in ks[:-1]:
            if isinstance(n,list): n=next(i for i in n if a in (i.get("key"),i.get("name")))
            else: n=n[a]
        assert ks[-1] in n, k
        n[ks[-1]]=yaml.safe_load(v)
    return d,raw
L._read=patched



if __name__ == "__main__":
    import statistics as st
    from concurrent.futures import ProcessPoolExecutor

    from tst.balance import v3

    v3.loaded()
    seeds = range(1, 21)
    jobs = [(a, s, v3.LONG_TURNS) for s in seeds for a in ("full_integrator", "devices_regions")]
    with ProcessPoolExecutor(4) as ex:
        runs = list(ex.map(v3.play, jobs))
    d = {(r.strategy, r.seed): r for r in runs}
    for s in seeds:
        a, b = d["full_integrator", s], d["devices_regions", s]
        print("I1RUN", s, f"{a.margin * 100:.2f} {b.margin * 100:.2f} {a.arr // 100} {b.arr // 100}")
    for lo, hi in ((1, 10), (11, 20), (1, 20)):
        q = range(lo, hi + 1)
        g = st.median(d["full_integrator", s].margin for s in q) - st.median(
            d["devices_regions", s].margin for s in q
        )
        print("I1GAP", OV, lo, hi, f"{g * 100:+.2f}")
