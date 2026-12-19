"""A medical study can't start before December 2009 in a pre-2010 game: Design.redesign_until's
default -1 reads as 'being redesigned' while state.turn < -1."""
from tst.balance import m50
from tst.sim.actions.products import CreateProduct
from tst.sim.medical.actions import DesignDevice, StartStudy
from tst.sim.medical import data as md

for year in (2010, 2008, 1995):
    g = m50.start(1, year)
    fid = g.founder_id
    ok = g.act(CreateProduct(fid, "Pulse", "wearables_diagnostics", ("consumer",)))
    pid = next(p.id for p in g.state.products if p.name == "Pulse")
    ok2 = g.act(DesignDevice(fid, pid, "arrhythmia_detection"))
    d = md.design_of(g.state, pid)
    try:
        from tst.sim.medical import studies
        studies.start(g.state, next(p for p in g.state.products if p.id == pid), "feasibility", None, g.loaded.game_data)
        res = "study starts"
    except Exception as e:  # noqa
        res = f"{type(e).__name__}: {e}"
    print(year, g.state.turn, "create", ok, "design", ok2, "redesign_until", d.redesign_until if d else None, "->", res)
