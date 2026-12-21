"""The recorded known misses (tst/balance/known_misses.py): within the bound a miss is known,
beyond it or unlisted it fails (2026-11-05). M15a closed T2 and M10.T3 and recorded V3.ai
(owner M23) and V5's launch clauses (owner M23); M23b recorded I1 at year 30 (owner M28); M43
owned all four from its sub-task 1; M46 moved every entry M43 owned to M57, tightened bounds
and closed V3.margin and M10b.T1.spacing."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from tst.balance.known_misses import KNOWN_MISSES, known_miss, verdict
from tst.balance.report import Row, table


def _ai(gap: float) -> Row:
    """30.7 V3's AI arm: integrator_ai's margin gap over ai_regions, +3 to +10 points."""
    return Row(
        "V3.ai", "margin gap", f"{gap:+.1%}", "+3 to +10 pts", 0.03 <= gap <= 0.10, score=-gap
    )


def test_the_list_after_m46() -> None:
    """M46 sub-task 3: no entry is owned by a finished milestone; every one M43 owned (and the
    "v6 balance" pass's) moves to M57. M60 closed M37's 2069 month and M52's 2100 month (Reece's
    rule, PM ruling 2026-11-28: every month under 1,000 ms runner-adjusted)."""
    assert [m.target for m in KNOWN_MISSES][:4] == ["V3.ai", "I1", "M22.T2.variant", "V4.T2"]
    # M57 (its brief, sub-task 7): every row is carried to v7; M61 owned each to a v7
    # milestone; M67r-B (ruling 8): only an unmerged one (test_owners_are_unmerged)
    for closed in (
        "T2",
        "M10.T3",
        # V3.margin: closed in M46, reopened by M67r-B (Reece, 2026-12-08; test_m67r_b_rows)
        "M10b.T1.spacing",
        "V4.T1.2",
        "V3.ai.survival",
        "M9.spread.africa",
        "M37.2069_month",
        "M52.2100_month",
        "V4",  # M61: closed by the CMO's 10% (1.30x on seeds 1-10)
        # V4.T2: closed by M61 (2, 2 and 4 of 10), reopened by M67 at 6 (test_m67_rows)
        "V5.cells",  # M62: closed (99% and 98% of cells, weekly 47197650772)
        "V5.cats",  # M62: closed (no category-decade empty in more than 2 runs)
        # M67 (sub-task 6): met on branch nightly 48716107256 and weekly 48716110469
        "M13b.T1",  # 8/10 seeds
        "M13b.stage3",  # 10/10 seeds reach stage 3
        # M13b.T5: 7/10 seeds; reopened by M71r-A at 6 (test_m71r_a_rows)
        "V4.T1.3",  # 0.99-1.03x
        "V3.margin",  # in its band
        "M31.T3",  # 6.7% of revenue
        "M51.T2.hard_rivals",  # a 10.6% drop
        "M52.economy_2100",  # 1,486-1,655x below int64 (the beyond-2070 goods rule)
        # M68 (sub-task 6): met on branch nightly 49052209184, weekly 49059024876 and local runs
        "V1",  # research_heavy 4 of 10
        "V1.30",  # 4 strategies with a win over 30 seeds
        "V2.wins",  # 4 of 10
        "V4.T1.1",  # 0.98-1.05x
        "V4.T4",  # +68 to +69 months
        "V5.T1.cloud_first",  # 0.95-1.12x
        "M13b.T3",  # +19 points
        "M17.T3",  # seed 3's 3.1 points
        "M17.T5",  # germanium 6 of 10
        "M19.T1",  # a 10.9% median IRR
        "M21.T3",  # 12.4% at 80% use on seed 3
        # M24.T3: closed by M68 (blitzscale 6 of 10), reopened by M71 (test_m71_rows)
        "M46.listed_capital",  # a 7.0% lift
    ):
        assert known_miss(closed) is None


def test_v3_ai_known_until_two_points_below() -> None:
    assert verdict(_ai(0.05)) == "ok"
    assert [verdict(_ai(g)) for g in (0.009, 0.0, -0.02)] == ["known"] * 3
    assert verdict(_ai(-0.03)) == "fail"


def test_i1_known_until_its_year_30_reading_minus_two_points() -> None:
    """formulas 43 I1 at year 30: -0.3 points on M57, known down to -1.0 (M57; M46 -1.5)."""

    def i1(gap: float) -> Row:
        return Row("I1", "margin gap", f"{gap:+.1%}", "+3 to +10", 0.03 <= gap <= 0.10, score=-gap)

    assert verdict(i1(0.04)) == "ok"
    assert [verdict(i1(g)) for g in (0.001, -0.003, -0.01)] == ["known"] * 3
    assert verdict(i1(-0.011)) == "fail"


def test_closed_and_unlisted_misses_fail_and_the_table_says_known() -> None:
    t2 = Row("T2", "wins per strategy", "steady 8", "each <= 6/10", False, True, score=0.8)
    covenant = Row("M10.T3", "covenants", "70%", "20-60%", False, True, score=0.7)
    assert verdict(t2) == "fail" and verdict(covenant) == "fail"
    assert verdict(Row("T8", "printed", "$1", "printed", None)) == "printed"
    assert verdict(Row("V3.ai", "gap", "x", "y", False)) == "fail"  # no score: no pass
    text = table([_ai(0.009), t2])
    assert text.splitlines()[0].endswith("KNOWN MISS (v8)") and "FAIL T2" in text


def test_m35b_carries_t4_and_closes_t1_2() -> None:
    """M35b's v4 misses (docs/tasks/M35b-v4-balance.md): T1.2 closed by M57 (1.03-1.07x on
    seeds 1-30), so any miss fails; T4 known while power_hyperscaler's capacity was never later
    than cloud_steady's, owned by M67 from M61 and by v8 from M67, and closed by M68 (+68 to
    +69 months: power.queue.min_mw 10), so any miss fails."""
    assert known_miss("V4.T4") is None

    def t12(r: float) -> Row:
        return Row(
            "V4.T1.2", "ratio", f"{r:.2f}x", "0.90-1.40x", 0.9 <= r <= 1.4, score=abs(r - 1.15)
        )

    def t4(gap: float) -> Row:
        return Row("V4.T4", "gap", f"{gap:+.0f}", ">= 12", gap >= 12, score=-gap)

    assert verdict(t12(1.0)) == "ok" and verdict(t4(24)) == "ok"
    assert [verdict(t12(r)) for r in (0.89, 0.80, 1.51)] == ["fail"] * 3
    assert [verdict(t4(g)) for g in (11, 0, -1)] == ["fail"] * 3


def test_m37_money_is_closed_by_m43a() -> None:
    """The PM's money guard (2026-11-17; M37's brief, decision 22) passes since M43a's market
    ceilings (1.48e16 cents at most by 2069, seeds 1-4): no known miss, so any value over
    1.0e18 cents fails."""
    from tst.balance.m37 import MoneyRow

    assert "M37.money" not in [m.target for m in KNOWN_MISSES]

    def money(cents: float) -> MoneyRow:
        return MoneyRow("M37.money", cents < 1.0e18, cents / 1.0e18, f"{cents:.1e}")

    assert verdict(money(9.0e17)) == "ok"
    assert verdict(money(1.1e18)) == "fail"


def test_m43a_misses_are_known_to_m57_within_their_bounds() -> None:
    """PM, 2026-11-18 (M43a brief, decision 10): earlier guards moved by M43a's targeted
    recalibrations, owned by M43 and from M46 by M57, each with its bound (M22's tightened to
    21% and V3.margin closed in M46)."""
    from tst.balance.known_misses import Reading
    from tst.balance.report import Row

    assert known_miss("M22.T2.variant").owner == "v8"  # type: ignore[union-attr]
    assert known_miss("V4.T1.1") is None  # M68: closed (0.98-1.05x)
    # V2.wins closed by steady_regions' once-a-month marketing (PM ruling 2026-11-21): 4/10;
    # M61 (Reece, 2026-12-01) carries it to M67 at 6 of 10, as V1 (test_m61_rows)
    # closed by M43 sub-task 3 (25.1's floor at the game's economy): 10/10 listed

    def reading(target: str, score: float) -> str:
        return verdict(Reading(target, False, score))

    assert known_miss("M13.T2.blitzscale") is None
    assert reading("M13.T2.blitzscale", -1.0) == "fail"
    assert verdict(Reading("M13.T2.steady", False, -3.0)) == "fail"  # steady is not covered
    assert reading("M13b.T1", -6.0) == "fail"  # M67: closed (8 of 10)
    assert reading("M22.T2.variant", 0.215) == "known" and reading("M22.T2.variant", 0.22) == "fail"

    def row(target: str, score: float) -> str:
        return verdict(Row(target, "", "", "", False, score=score))

    # closed in M46 (+0.4 pts); reopened by M67r-B; closed again by M67 (in its band)
    assert row("V3.margin", 0.0189) == "fail"
    # M67 (Reece, 2026-12-11) bounded it at main's worst printed shard, 0.75x; M68 closed it
    assert row("V4.T1.1", 0.405) == "fail"


def test_m57_rows() -> None:
    """M57: M54.T5 known while the median cut is at least 14% (24-month forwards; M67r-A: at
    its 12.785% reading), M52's economy while 2100 revenue is at least about 333x below int64."""
    from tst.balance.known_misses import Reading

    assert verdict(Reading("M54.T5", False, 0.02215)) == "known"  # M67r-A's reading
    assert verdict(Reading("M54.T5", False, 0.0222)) == "fail"
    # M67: closed by the beyond-2070 goods rule (scores 0.60-0.67, weekly 48716110469)
    assert verdict(Reading("M52.economy_2100", True, 0.67)) == "ok"
    assert verdict(Reading("M52.economy_2100", False, 1.1)) == "fail"


def test_m57r_b_rows() -> None:
    """M57r-B (review 10 items 24, 25, 36; ruling 6): M9's Africa cell, the AI-first scripts'
    survival and M51's carried rules are known misses, each bounded at its reading; V3.ai's
    unmeasurable row is a failure no bound covers."""
    from math import inf

    from tst.balance.known_misses import Reading

    assert verdict(Reading("M9.spread.africa", False, 1.0)) == "fail"  # M57: closed (MTN's line)
    assert verdict(Reading("V3.ai.survival", False, 6.0)) == "fail"  # M57: closed (3 of 10)
    assert (
        verdict(Row("V3.ai", "margin gap", "unmeasurable", "+3 to +10", False, score=inf)) == "fail"
    )
    # M71r-A (review 12 R12-45): bounded at M68's reading (no drop), so M51's 3% rise now fails
    assert verdict(Reading("M51.T2.no_acquisitions", False, 0.10)) == "known"
    assert verdict(Reading("M51.T2.no_acquisitions", False, 0.10 - (1 - 569.5 / 553.0))) == "fail"
    assert verdict(Reading("M51.T2.hard_rivals", False, 0.10)) == "fail"  # past a 1% drop's


def test_m61_rows() -> None:
    """M61 (Reece, 2026-12-01): research_heavy's 6 of 10 wins (V1, V2.wins) carried to M67,
    since every research key that closes them takes 21.8 target 2 below its band; M67 carried
    them to v8 at the same reading; M68 closed both (4 of 10), so any miss fails."""

    def row(target: str, score: float) -> str:
        return verdict(Row(target, "", "", "", False, score=score))

    for target in ("V1", "V2.wins"):
        assert known_miss(target) is None
        assert row(target, 6.0) == "fail"


def test_m61_carried_rows() -> None:
    """M61 (Reece, 2026-12-02): misses red on main too, carried at M61's readings; V5.cells
    moved to research_heavy's 69% (closed by M62); the rival field's rows owned by M62."""
    from tst.balance.known_misses import Reading

    def row(target: str, score: float) -> str:
        return verdict(Row(target, "", "", "", False, score=score))

    bounds = {
        "V5.T1.ev_integrator": (0.355, "v8"),  # M71r-A (R12-45): M68's 0.80x (M61: 0.705x)
        # M67 (Reece, 2026-12-11): main's worst printed shard, 0.88x (M61: 0.896x)
        "V5.T1.space_and_defence": (0.275, "v8"),
        "M50.T2.rounds": (0.7334, "v8"),  # M67r-A: a 33.3% rise (M61: 7.4%, 0.474)
    }
    for target, (bound, owner) in bounds.items():
        assert known_miss(target).owner == owner  # type: ignore[union-attr]
        assert row(target, bound) == "known" and row(target, bound + 0.002) == "fail"
    assert known_miss("V4.T1.3") is None  # M67: closed (0.99-1.03x)
    assert known_miss("M51.T2.hard_rivals") is None  # M67: closed (a 10.6% drop)
    assert verdict(Reading("M50.T2.rounds", True, -0.1)) == "ok"


ROOT = Path(__file__).resolve().parents[3]
ROADMAP = ROOT / "docs" / "roadmap.md"
TASKS = ROOT / "docs" / "tasks"
MILESTONE = re.compile(r"^M\d+[a-z]*(?:-[A-Z])?$")  # M67, M59b, M71r-A
VERSION = re.compile(r"^v\d+$")  # v8: a version whose milestones are not yet named


def repo_tags() -> set[str]:
    """The repository's tags. CI's `check` shards fetch the milestone and release tags
    (check.yml); a clone without them can't tell a merged milestone from an open one."""
    out = subprocess.run(
        ["git", "tag", "--list"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.split()
    return set(out)


def owner_problem(owner: str, tags: set[str], roadmap: str, briefs: set[str]) -> str | None:
    """Why `owner` can't own a row, or None. M71r-B (review 12 R12-26): merged state comes from
    the tags the merge workflow creates, not the roadmap's Round column, which still read M68 and
    M50c as round 1 after `m68-done` and `m50c-done` existed:

    - a milestone owns a row until its `mX-done` tag exists, and must have a brief or a roadmap
      row (M73, named before its brief is written);
    - a version (v8) owns a row until its release tag `v8.0.0` exists.
    """
    if MILESTONE.match(owner):
        if f"{owner.lower()}-done" in tags:
            return f"{owner} has merged ({owner.lower()}-done)"
        if owner not in briefs and not re.search(rf"\b{re.escape(owner)}\b", roadmap):
            return f"{owner} has no brief in docs/tasks and no roadmap row"
        return None
    if VERSION.match(owner):
        if f"{owner}.0.0" in tags:
            return f"{owner} is released ({owner}.0.0)"
        return None
    return f"{owner!r} is neither a milestone (M71r-A) nor a version (v8)"


def _briefs() -> set[str]:
    out = set()
    for path in TASKS.glob("M*.md"):
        m = re.match(r"(M\d+[a-z]*(?:-[A-Z])?)(?:-|\.md)", path.name)
        if m:
            out.add(m[1])
    return out


def test_owners_are_unmerged_milestones() -> None:
    """Review 11 ruling 8 (item 23): only an unmerged milestone (or an unreleased version) can
    own a row; M51.T2.hard_rivals was still owned by M62 after it merged."""
    tags = repo_tags()
    assert sum(t.endswith("-done") for t in tags) >= 50, (
        "no milestone tags here: fetch them (git fetch --tags) so the owner check can read "
        "which milestones have merged"
    )
    roadmap = ROADMAP.read_text(encoding="utf-8")
    briefs = _briefs()
    stale = {
        m.target: problem
        for m in KNOWN_MISSES
        if (problem := owner_problem(m.owner, tags, roadmap, briefs)) is not None
    }
    assert not stale, f"rows owned by merged or unknown milestones: {stale}"


def test_the_owner_check_reads_tags() -> None:
    """Review 12 R12-26's plants: M68 and M50c (merged, still round 1 in the roadmap), a
    released version, and an unknown owner each fail; open ones pass."""
    tags = {"m68-done", "m50c-done", "m67r-b-done", "v7.0.0", "v7.1.0"}
    roadmap = "| M68, v8 balance pass one | A | 1 |\n| M50c, the 1995 start | B | 1 |\nM73 next"
    briefs = {"M68", "M50c", "M71r-A", "M67r-B"}
    assert owner_problem("M68", tags, roadmap, briefs) == "M68 has merged (m68-done)"
    assert owner_problem("M50c", tags, roadmap, briefs) is not None
    assert owner_problem("M67r-B", tags, roadmap, briefs) is not None
    assert owner_problem("v7", tags, roadmap, briefs) == "v7 is released (v7.0.0)"
    assert owner_problem("v8", tags, roadmap, briefs) is None
    assert owner_problem("M71r-A", tags, roadmap, briefs) is None
    assert owner_problem("M73", tags, roadmap, briefs) is None  # named on the roadmap
    assert owner_problem("M99", tags, roadmap, briefs) is not None
    assert owner_problem("balance", tags, roadmap, briefs) is not None


def test_the_live_tags_mark_m68_and_m50c_merged() -> None:
    tags = repo_tags()
    briefs = _briefs()
    for merged in ("M68", "M50c", "M67r-B"):
        assert owner_problem(merged, tags, "", briefs) is not None, merged


def test_every_row_carries_a_number() -> None:
    """Review 11 ruling 8: every row's reason states its reading; "within its bound" alone is
    not a reading."""
    for m in KNOWN_MISSES:
        assert re.search(r"\d", m.reason.split(":", 1)[-1]), m.target
        assert "within its bound" not in m.reason, m.target


def test_m67r_b_rows() -> None:
    """M67r-B (review 11 item 23): M50's failures clause, M46's listed capital and M31 T3, red
    with no row, and V3.margin (the scripts' renewals), each bounded at its reading and owned
    by M67; M51.T2.hard_rivals re-owned from merged M62. M67 closed M31.T3, V3.margin and
    M51.T2.hard_rivals and carried the other two to v8."""
    from math import inf

    from tst.balance.known_misses import Reading

    for target, bound in (
        ("M50.T2.failures", 2.0),  # M67r-A: 0x (M57: 0.276x, 1.724) against >= 2x
    ):
        assert known_miss(target).owner == "v8"  # type: ignore[union-attr]
        assert verdict(Reading(target, False, bound)) == "known"
        assert verdict(Reading(target, False, bound + 0.001)) == "fail"
        assert verdict(Reading(target, False, inf)) == "fail"  # unmeasurable
    for closed in ("M31.T3", "V3.margin", "M51.T2.hard_rivals", "M46.listed_capital"):  # met
        assert known_miss(closed) is None


def test_m67r_a_rows() -> None:
    """M67r-A (decision 20; Reece, 2026-12-09): the guards that miss on the branch, each
    bounded at its reading on nightly 48218990112 and owned by M67; M50's and M54's rows moved
    to their readings. M67 closed M13b's two and carried the rest to v8."""
    from tst.balance.known_misses import Reading

    for target, reading, bound in (
        ("M54.T5", 0.022150003242795285, 0.02216),  # a 12.785% median cut
        ("M50.T2.rounds", 0.7333333333333333, 0.7334),  # 4/21 against 11/77
        ("M50.T2.failures", 2.0, 2.0),  # 0/14 against 2/5
    ):
        row = known_miss(target)
        assert row is not None and row.owner == "v8" and row.worse_than == bound, target
        assert verdict(Reading(target, False, reading)) == "known", target
        assert reading <= bound < reading + 0.0001, target
    assert verdict(Reading("M13b.stage3", False, -6.0)) == "fail"  # M67: closed (10 of 10)
    # M68: closed by its keys (germanium 6 of 10; 10.9% median IRR; 12.4% at 80% use)
    assert verdict(Reading("M17.T5", False, 1.0)) == "fail"
    assert verdict(Reading("M19.T1", False, 0.002)) == "fail"
    assert verdict(Reading("M21.T3", False, 0.006)) == "fail"


def test_m67_rows() -> None:
    """M67 (sub-task 6; Reece, 2026-12-11 and 2026-12-12): misses red on main too (rule 3) or
    seed luck on seeds 1-10 (rule 4), and V1's 30-seed clause, each new row owned by v8 and
    bounded at its reading (on main's worst printed shard where main reads worse)."""
    from tst.balance.known_misses import Reading

    for target, reading, bound in (
        ("V4.T2", 5.0, 5.0),  # M71r-A (R12-45): litho_bet 5 of 10, M68's reading (M67: 6)
        ("M51.T1.ev_maker", 1.0, 1.0),  # the sensible script 9 of 10 (main 9)
    ):
        row = known_miss(target)
        assert row is not None and row.owner == "v8" and row.worse_than == bound, target
        assert verdict(Reading(target, False, reading)) == "known", target
        assert verdict(Reading(target, False, bound + 0.01)) == "fail", target
    # M68 closed V1.30, V5.T1.cloud_first, M13b.T3, M17.T3 and M24.T3: any miss fails (M71
    # reopened M24.T3: test_m71_rows)
    for target, score in (
        ("V1.30", 1.0),
        ("V5.T1.cloud_first", 0.46),
        ("M13b.T3", 0.13),
        ("M17.T3", 0.0007),
    ):
        assert verdict(Reading(target, False, score)) == "fail", target
    assert all(m.owner == "v8" for m in KNOWN_MISSES)


def test_m72_rows() -> None:
    """M72: M50b's and M50c's printed targets, red on main too, and the misses after M72's
    wage index and dated world (Reece: index all, re-tune, record what misses), each owned by
    v8 and bounded at M72's reading: a reading beyond it, or an unmeasurable one, fails. M24.T3
    is M71's row (test_m71_rows), which M72's reading (4 of 10) is within."""
    from math import inf

    from tst.balance.known_misses import Reading

    for target, bound in (
        ("M50b.T2.goal", 2.0),  # Survive the bust won 10 of 10 (3-8)
        ("M50c.T1.rivals_2000", 1.471),  # 2.771x (0.7-1.3x)
        ("M50c.T1.rivals_2008", 0.113),  # 1.413x (0.7-1.3x)
        ("M50c.T3", 6.0),  # 0 of 10 listers fail (>= 6), as main
        ("M70.T2", 0.066),  # 23% of 47 months (>= 30%)
        ("M26.T2", 0.371),  # known founders' survival 0.93x blind (>= 1.3x)
        ("M8.support", 0.0035),  # support seats 1.0765x (>= 1.08x)
        ("M11.T2", 0.0021),  # research / steady net ARR 1.0979x (>= 1.10x)
        ("M27.T1", 0.2711),  # M71r-A's row at M72's 1.4710x (0.85-1.2x; Reece, 2026-12-21)
    ):
        row = known_miss(target)
        assert row is not None and row.owner == "v8" and row.worse_than == bound, target
        assert verdict(Reading(target, False, bound)) == "known", target
        assert verdict(Reading(target, False, bound + 0.001)) == "fail", target
        assert verdict(Reading(target, False, inf)) == "fail", target


def test_m71r_a_rows() -> None:
    """Review 12 ruling 1: M13b.T5, red on main since M68 with no row, bounded at its reading
    (6 of 10 on the branch and on main); E2's event morale at the branch's worst seed (seed
    variance: 1 of 30 seeds out on main and on the branch); M27 40.10 T1 at its reading (1.228x,
    inside main's 1.356x; M72 moved its bound to 1.471x, test_m72_rows); M10 T2 is read as a
    row and was met on M71r-A's branch, with no known miss (M71's P20 fix then gave it one:
    test_m71_rows)."""
    from tst.balance.known_misses import Reading

    assert known_miss("M13b.T5").owner == "v8"  # type: ignore[union-attr]
    assert verdict(Reading("M13b.T5", False, -6.0)) == "known"
    assert verdict(Reading("M13b.T5", False, -5.0)) == "fail"
    assert verdict(Reading("E2.morale", False, 4.05)) == "known"  # seed variance, rule 4
    assert verdict(Reading("E2.morale", False, 4.06)) == "fail"
    assert known_miss("M27.T1").owner == "v8"  # type: ignore[union-attr]
    assert verdict(Reading("M27.T1", False, 0.0277)) == "known"  # M72 moved the bound: below
    # M71 (P20, Reece 2026-12-20) gave M10 T2 a row at its reading once merged: test_m71_rows


def test_every_ci_job_running_the_check_tests_fetches_the_tags() -> None:
    import yaml

    workflows = ROOT / ".github" / "workflows"
    for name, job in (("check.yml", "shard"), ("nightly.yml", "check-durations")):
        steps = yaml.safe_load((workflows / name).read_text(encoding="utf-8"))["jobs"][job]["steps"]
        runs = " ".join(str(s.get("run", "")) for s in steps)
        assert "refs/tags/m*-done" in runs and "refs/tags/v*" in runs, (name, job)
        make = next(i for i, s in enumerate(steps) if "make check" in str(s.get("run", "")))
        fetch = next(i for i, s in enumerate(steps) if "refs/tags/" in str(s.get("run", "")))
        assert fetch < make, (name, job)


def test_m71_rows() -> None:
    """M71 (Reece, 2026-12-20): P20's fix (no private round or SAFE once listed) took away the
    scripts' post-IPO down rounds; M24.T3 reopened, M10.T2 and M10d.blitzscale new, owned by v8
    and bounded at M71's readings."""
    from tst.balance.known_misses import Reading

    for target, reading, bound in (
        ("M24.T3", 5.0, 5.0),  # blitzscale 1 of 10 (main 6)
        ("M10.T2", 4.035, 4.035),  # debt saves +0.965 points with M71r-A (main +5.4)
        ("M10d.blitzscale", 0.5 - 0.4235294117647059, 0.0765),  # 0.42 a year (main 0.55)
    ):
        row = known_miss(target)
        assert row is not None and row.owner == "v8" and row.worse_than == bound, target
        assert verdict(Reading(target, False, reading)) == "known", target
        assert verdict(Reading(target, False, bound + 0.01)) == "fail", target
