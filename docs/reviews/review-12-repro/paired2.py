"""Review 12 probe 2: unmarked person fields that sync_state never rewrites (tags, work style,
interests), written straight into the save, then the harness's `shown` diffed."""
import sys, json, tempfile
from pathlib import Path
sys.path.insert(0, ".")
from sqlalchemy import insert, update, select
from tests.hidden import harness as h
from tests.conftest import DATA_DIR
from tst.loader import load_all
from tst.db.repository import save_path, write_session
from tst.db.models import PersonTagRow, PersonRow, PersonInterestRow

loaded = load_all(DATA_DIR)
root = Path(tempfile.mkdtemp(prefix="paired2"))
base = root / "base"; base.mkdir()
planted = h.build_base(base, loaded)
with h.copy_of(base, root / "ref") as ref:
    ref_shown = h.shown(ref, loaded, planted)

def add_tags(pid, tags):
    def f(s):
        have = set(s.scalars(select(PersonTagRow.tag).where(PersonTagRow.person_id == pid)))
        n = len(have)
        for t in tags:
            if t not in have:
                s.execute(insert(PersonTagRow).values(person_id=pid, tag=t, position=n)); n += 1
    return f

def work_style(pid):
    def f(s):
        cur = s.scalar(select(PersonRow.work_style).where(PersonRow.id == pid))
        new = "seller" if cur != "seller" else "researcher"
        s.execute(update(PersonRow).where(PersonRow.id == pid).values(work_style=new))
        print("  work style", cur, "->", new)
    return f

cases = {
  "tags_employee_b": add_tags(planted.b, ["toxic_high_performer", "job_hopper"]),
  "tags_employee_a": add_tags(planted.a, ["politician", "credit_taker"]),
  "tags_poach_candidate": add_tags(planted.poach, ["job_hopper", "toxic_high_performer"]),
  "work_style_poach_candidate": work_style(planted.poach),
  "work_style_employee_b": work_style(planted.b),
}
for name, f in cases.items():
    with h.copy_of(base, root / name) as folder:
        with write_session(save_path(folder, h.SLUG)) as s:
            f(s)
        got = h.shown(folder, loaded, planted)
    diff = h.differences(ref_shown, got)
    print(f"== {name}: {len(diff)} differing surfaces", flush=True)
    Path(f"p2_{name}.json").write_text(
        json.dumps({k: [ref_shown.get(k), got.get(k)] for k in diff}, indent=1))
    for k in diff[:30]: print("   ", k, flush=True)
