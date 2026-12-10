"""The recorded known misses (tst/balance/known_misses.py): within the bound a miss is known,
beyond it or unlisted it fails (2026-11-05). M15a closed T2 and M10.T3 and recorded V3.ai
(owner M23) and V5's launch clauses (owner M23); M23b recorded I1 at year 30 (owner M28); M43
owned all four from its sub-task 1; M46 moved every entry M43 owned to M57, tightened bounds
and closed V3.margin and M10b.T1.spacing."""

from __future__ import annotations

import re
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
    assert [m.target for m in KNOWN_MISSES][:4] == ["V3.ai", "I1", "V4.T4", "M13b.T1"]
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
        "V4.T2",  # M61: closed (2, 2 and 4 of 10 on seeds 1-30)
        "V5.cells",  # M62: closed (99% and 98% of cells, weekly 47197650772)
        "V5.cats",  # M62: closed (no category-decade empty in more than 2 runs)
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
    assert text.splitlines()[0].endswith("KNOWN MISS (M67)") and "FAIL T2" in text


def test_m35b_carries_t4_and_closes_t1_2() -> None:
    """M35b's v4 misses (docs/tasks/M35b-v4-balance.md): T1.2 closed by M57 (1.03-1.07x on
    seeds 1-30), so any miss fails; T4 known while power_hyperscaler's capacity is never later
    than cloud_steady's, owned by M67 from M61."""
    assert [m.target for m in KNOWN_MISSES][2] == "V4.T4"  # M62: V5.cells and V5.cats closed
    assert known_miss("V4.T4").owner == "M67"  # type: ignore[union-attr]

    def t12(r: float) -> Row:
        return Row(
            "V4.T1.2", "ratio", f"{r:.2f}x", "0.90-1.40x", 0.9 <= r <= 1.4, score=abs(r - 1.15)
        )

    def t4(gap: float) -> Row:
        return Row("V4.T4", "gap", f"{gap:+.0f}", ">= 12", gap >= 12, score=-gap)

    assert verdict(t12(1.0)) == "ok" and verdict(t4(24)) == "ok"
    assert [verdict(t12(r)) for r in (0.89, 0.80, 1.51)] == ["fail"] * 3
    assert [verdict(t4(g)) for g in (11, 0)] == ["known"] * 2
    assert verdict(t4(-1)) == "fail"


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

    for target in ("M13b.T1", "M22.T2.variant", "V4.T1.1"):
        assert known_miss(target).owner == "M67"  # type: ignore[union-attr]
    # V2.wins closed by steady_regions' once-a-month marketing (PM ruling 2026-11-21): 4/10;
    # M61 (Reece, 2026-12-01) carries it to M67 at 6 of 10, as V1 (test_m61_rows)
    # closed by M43 sub-task 3 (25.1's floor at the game's economy): 10/10 listed

    def reading(target: str, score: float) -> str:
        return verdict(Reading(target, False, score))

    assert known_miss("M13.T2.blitzscale") is None
    assert reading("M13.T2.blitzscale", -1.0) == "fail"
    assert verdict(Reading("M13.T2.steady", False, -3.0)) == "fail"  # steady is not covered
    assert reading("M13b.T1", -6.0) == "known" and reading("M13b.T1", -5.0) == "fail"
    assert reading("M22.T2.variant", 0.215) == "known" and reading("M22.T2.variant", 0.22) == "fail"

    def row(target: str, score: float) -> str:
        return verdict(Row(target, "", "", "", False, score=score))

    # closed in M46 (+0.4 pts); reopened by M67r-B at its reading (test_m67r_b_rows)
    assert row("V3.margin", 0.0189) == "known" and row("V3.margin", 0.0190) == "fail"
    # M61 (Reece, 2026-12-02): known down to 0.817x, M61's reading (was 0.85x)
    assert row("V4.T1.1", 0.333) == "known" and row("V4.T1.1", 0.334) == "fail"


def test_m57_rows() -> None:
    """M57: M54.T5 known while the median cut is at least 14% (24-month forwards; M67r-A: at
    its 12.785% reading), M52's economy while 2100 revenue is at least about 333x below int64."""
    from tst.balance.known_misses import Reading

    assert verdict(Reading("M54.T5", False, 0.02215)) == "known"  # M67r-A's reading
    assert verdict(Reading("M54.T5", False, 0.0222)) == "fail"
    assert verdict(Reading("M52.economy_2100", False, 2.85)) == "known"
    assert verdict(Reading("M52.economy_2100", False, 3.1)) == "fail"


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
    assert verdict(Reading("M51.T2.no_acquisitions", False, 0.10 - (1 - 569.5 / 553.0))) == "known"
    assert verdict(Reading("M51.T2.hard_rivals", False, 0.10)) == "fail"  # past a 1% drop's


def test_m61_rows() -> None:
    """M61 (Reece, 2026-12-01): research_heavy's 6 of 10 wins (V1, V2.wins) carried to M67,
    since every research key that closes them takes 21.8 target 2 below its band."""

    def row(target: str, score: float) -> str:
        return verdict(Row(target, "", "", "", False, score=score))

    for target in ("V1", "V2.wins"):
        assert known_miss(target).owner == "M67"  # type: ignore[union-attr]
        assert row(target, 6.0) == "known" and row(target, 7.0) == "fail"


def test_m61_carried_rows() -> None:
    """M61 (Reece, 2026-12-02): misses red on main too, carried at M61's readings; V5.cells
    moved to research_heavy's 69% (closed by M62); the rival field's rows owned by M62."""
    from tst.balance.known_misses import Reading

    def row(target: str, score: float) -> str:
        return verdict(Row(target, "", "", "", False, score=score))

    bounds = {
        "V4.T1.3": (0.257, "M67"),  # 0.893x
        "V5.T1.ev_integrator": (0.446, "M67"),  # 0.705x
        "V5.T1.space_and_defence": (0.255, "M67"),  # 0.896x
        "M50.T2.rounds": (0.7334, "M67"),  # M67r-A: a 33.3% rise (M61: 7.4%, 0.474)
    }
    for target, (bound, owner) in bounds.items():
        assert known_miss(target).owner == owner  # type: ignore[union-attr]
        assert row(target, bound) == "known" and row(target, bound + 0.002) == "fail"
    # M67r-B (ruling 8): M62 merged, so its row passed to M67 (test_m67r_b_rows)
    assert known_miss("M51.T2.hard_rivals").owner == "M67"  # type: ignore[union-attr]
    assert verdict(Reading("M50.T2.rounds", True, -0.1)) == "ok"


ROADMAP = Path(__file__).resolve().parents[3] / "docs" / "roadmap.md"
ROW = re.compile(r"^\| (M\d+[a-z]?(?:-[A-Z])?),[^|]*\|[^|]*\| ([^|]+?) \|$")


def unmerged_milestones(text: str) -> set[str]:
    """The milestones the roadmap's current phase (its last table with a Round column) lists
    as not done: a row reading `| M67, ... | direction | 3 |` is unmerged; `| done |` merged."""
    phases = text.split("\n## Phase ")
    current = phases[-1]
    rows = [ROW.match(line) for line in current.splitlines()]
    return {m[1] for m in rows if m and m[2].strip() != "done"}


def test_owners_are_unmerged_milestones() -> None:
    """Review 11 ruling 8 (item 23): only an unmerged milestone can own a row; M51.T2.hard_rivals
    was still owned by M62 after it merged. The roadmap says which have merged."""
    open_ = unmerged_milestones(ROADMAP.read_text(encoding="utf-8"))
    assert "M67" in open_ and "M62" not in open_ and "M61" not in open_
    stale = {m.target: m.owner for m in KNOWN_MISSES if m.owner not in open_}
    assert not stale, f"rows owned by merged or unknown milestones: {stale}"


def test_the_roadmap_reader() -> None:
    text = (
        "## Phase 5: old\n| M50, x | B | 1 |\n## Phase 6: now\n| Milestone | Direction | Round |\n"
        "| --- | --- | --- |\n| M61, v7: done | A | done |\n| M67, polish | — | 3 |\n"
        "| M59b, nightly | engineering | 2 |\n"
    )
    assert unmerged_milestones(text) == {"M67", "M59b"}


def test_every_row_carries_a_number() -> None:
    """Review 11 ruling 8: every row's reason states its reading; "within its bound" alone is
    not a reading."""
    for m in KNOWN_MISSES:
        assert re.search(r"\d", m.reason.split(":", 1)[-1]), m.target
        assert "within its bound" not in m.reason, m.target


def test_m67r_b_rows() -> None:
    """M67r-B (review 11 item 23): M50's failures clause, M46's listed capital and M31 T3, red
    with no row, and V3.margin (the scripts' renewals), each bounded at its reading and owned
    by M67; M51.T2.hard_rivals re-owned from
    merged M62."""
    from math import inf

    from tst.balance.known_misses import Reading

    for target, bound in (
        ("M50.T2.failures", 2.0),  # M67r-A: 0x (M57: 0.276x, 1.724) against >= 2x
        ("M46.listed_capital", 0.0309),  # a 1.9% lift against >= 5%
        ("M31.T3", 0.009),  # 4.1% against >= 5%
        ("V3.margin", 0.0189),  # -1.89 pts against -1 or more (the scripts' renewals)
    ):
        assert known_miss(target).owner == "M67"  # type: ignore[union-attr]
        assert verdict(Reading(target, False, bound)) == "known"
        assert verdict(Reading(target, False, bound + 0.001)) == "fail"
        assert verdict(Reading(target, False, inf)) == "fail"  # unmeasurable
    assert known_miss("M51.T2.hard_rivals").owner == "M67"  # type: ignore[union-attr]


def test_m67r_a_rows() -> None:
    """M67r-A (decision 20; Reece, 2026-12-09): the guards that miss on the branch, each
    bounded at its reading on nightly 48218990112 and owned by M67; M50's and M54's rows moved
    to their readings."""
    from tst.balance.known_misses import Reading

    for target, reading, bound in (
        ("M13b.stage3", -6.0, -6.0),  # 6 of 10 seeds reach stage 3
        ("M13b.T5", -6.0, -6.0),  # the first-mover window on 6 of 10 seeds
        ("M17.T5", 1.0, 1.0),  # germanium on 5 of 10 seeds
        ("M19.T1", 0.10 - 0.09759532143438054, 0.00241),  # a 9.76% median IRR
        ("M21.T3", 0.12 - 0.11355667512944134, 0.00645),  # 11.36% at 80% use
        ("M54.T5", 0.022150003242795285, 0.02216),  # a 12.785% median cut
        ("M50.T2.rounds", 0.7333333333333333, 0.7334),  # 4/21 against 11/77
        ("M50.T2.failures", 2.0, 2.0),  # 0/14 against 2/5
    ):
        row = known_miss(target)
        assert row is not None and row.owner == "M67" and row.worse_than == bound, target
        assert verdict(Reading(target, False, reading)) == "known", target
        assert reading <= bound < reading + 0.0001, target
    assert verdict(Reading("M13b.stage3", False, -5.0)) == "fail"  # 5 of 10
    assert verdict(Reading("M17.T5", False, 2.0)) == "fail"  # 4 of 10
