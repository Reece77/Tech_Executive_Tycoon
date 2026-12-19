"""Paired-state probe for hidden values the harness does not vary (review 12).
Builds the harness's planted save once, then applies each custom variation and diffs
everything the harness's `shown` covers."""
import sys, json, shutil, tempfile
from dataclasses import replace
from pathlib import Path
sys.path.insert(0, ".")
from tests.hidden import harness as h
from tests.conftest import DATA_DIR
from tst.loader import load_all
from tst.sim.state import with_person, with_reveal
from tst.sim.people.formulas import EXACT_HALF_WIDTH

loaded = load_all(DATA_DIR)
root = Path(tempfile.mkdtemp(prefix="paired"))
base = root / "base"; base.mkdir()
planted = h.build_base(base, loaded)
print("planted", planted, flush=True)
with h.copy_of(base, root / "ref") as ref:
    ref_shown = h.shown(ref, loaded, planted)
print("base shown entries", len(ref_shown), flush=True)

def vary_skills(pid, delta=0.41):
    def change(state):
        p = state.person(pid)
        reveals = [r for r in state.reveals if r.person_id == pid]
        keys = [k for k, _ in p.skills.items]
        skip = set()
        for rv in reveals:
            for k in keys:
                rec = rv.record(k)
                if rec.hw < EXACT_HALF_WIDTH + abs(delta):
                    skip.add(k)
        items = tuple((k, v + (delta if v < 19 else -delta) if k not in skip else v) for k, v in p.skills.items)
        state = with_person(state, replace(p, skills=replace(p.skills, items=items)))
        moved = {k: (dict(items)[k] - dict(p.skills.items)[k]) for k in keys}
        for rv in reveals:
            attrs = tuple((k, replace(r, offset=r.offset + moved[k] / r.hw) if k in moved and moved[k] else r) for k, r in rv.attributes)
            state = with_reveal(state, replace(rv, attributes=attrs))
        print(f"  skills varied for {pid}: {sum(1 for k in keys if k not in skip)}/{len(keys)} (skipped exact {sorted(skip)})", flush=True)
        return state
    return change

def add_tag(pid, tag):
    def change(state):
        p = state.person(pid)
        return with_person(state, replace(p, tags=tuple(sorted(set(p.tags) | {tag}))))
    return change

def set_profile(pid):
    def change(state):
        p = state.person(pid)
        ws = "night_owl" if p.work_style != "night_owl" else "steady"
        return with_person(state, replace(p, interests=tuple(reversed(p.interests)) if len(p.interests) > 1 else ("x",), work_style=ws))
    return change

def salary_exp(pid):
    def change(state):
        p = state.person(pid)
        return with_person(state, replace(p, salary_expectation_cents=(p.salary_expectation_cents or 0) + 123_400))
    return change

which = sys.argv[1:]
variants = {
    "skills_poach_candidate": lambda: vary_skills(planted.poach),
    "skills_hire_candidate": lambda: vary_skills(planted.hire),
    "skills_employee_b": lambda: vary_skills(planted.b),
    "tag_employee_b": None,
    "profile_poach_candidate": lambda: set_profile(planted.poach),
    "salary_expectation_hire": lambda: salary_exp(planted.hire),
}
for name in which:
    work = root / name
    with h.copy_of(base, work) as folder:
        if name == "tag_employee_b":
            st, _ = h.read_state(folder)
            p = st.person(planted.b)
            tags = [t.key for t in loaded.game_data.tags] if hasattr(loaded.game_data, "tags") else []
            print("  b tags", p.tags, "candidates", tags[:12], flush=True)
            new = next(t for t in tags if t not in p.tags)
            ch = add_tag(planted.b, new)
        else:
            ch = variants[name]()
        try:
            h.write_variant(folder, ch)
        except h.NotPersisted:
            print(name, "NOT PERSISTED"); continue
        got = h.shown(folder, loaded, planted)
    diff = h.differences(ref_shown, got)
    print(f"== {name}: {len(diff)} differing surfaces", flush=True)
    out = Path(f"paired_{name}.json")
    out.write_text(json.dumps({k: [ref_shown.get(k), got.get(k)] for k in diff}, indent=1))
    for k in diff[:40]:
        print("   ", k)
print("root", root)
