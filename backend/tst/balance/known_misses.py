"""Recorded known misses of the balance targets (docs/balance-targets.md, "Known misses"): the
one list read by tools/balance_runner.py (`make balance`, CI's nightly "balance" job) and by
the nightly pytest balance tests (their xfail).

A known miss names its target, the milestone that owns the fix and a "worse than" bound on
the target's score. A miss within the bound prints KNOWN MISS (<owner>) and does not fail the
job; a miss beyond it, or a miss of any target not listed, still fails.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Final, Literal, Protocol


@dataclass(frozen=True, slots=True)
class KnownMiss:
    target: str  # the Row.target it covers, e.g. "T2"
    owner: str  # the milestone that owns the fix, e.g. "M15"
    worse_than: float  # the miss stays known while the row's score is at most this
    reason: str


# M46 (v6 balance pass one): every entry M43 owned was traced on M46's code and moved to M57
# (v6 balance and polish), the next balance pass, with its reading; bounds tightened where the
# reading allows (docs/tasks/M46-v6-balance-pass-one.md, decision 10). V3.margin closed.
# M57: every row re-read on M57's code and carried to v7 with its reading (bounds unchanged or
# tightened, never widened); M60 (v6 performance) closed the two turn-time rows.
# V3.ai.survival, M9.spread.africa and V4.T1.2 closed (docs/tasks/M57-...md).
# M61 (v7 balance pass one): every v7 row re-read on M61's code (nightly 46791283425, weekly
# 46791286162, seeds 1-30) and owned by a v7 milestone: M62 (rivals with strategies) where the
# miss is the rival field's, M67 (v7 balance and polish) otherwise. V4 and V4.T2 closed. Rows
# red on main too (rule 3) carried at M61's reading by Reece's decision (2026-12-02): V4.T1.3,
# V5.T1.ev_integrator, V5.T1.space_and_defence, M50.T2.rounds; V5.cells' and V4.T1.1's bounds
# moved to M61's readings (docs/tasks/M61-v7-balance-pass-one.md, Decisions made)
# M62: V5.cells and V5.cats closed (weekly 47197650772: 99% and 98% of cells, no empty
# category-decade), by rival founding by strategy (docs/tasks/M62-rivals-with-strategies.md)
# M67 (v7 balance and polish, sub-task 6): every row re-read on M67's code (branch nightly
# 48716107256 and weekly 48716110469 on b08fd35; main's nightly 48479220388 and weekly 48479223395
# on acc561a) and either closed (met) or carried to v8 with its reading, bounds unchanged or
# tightened, except where main itself reads worse (V4.T1.1, V5.T1.space_and_defence): there the
# bound is main's worst shard reading (Reece, 2026-12-11: "v8 rows at worst reading"). Closed:
# M13b.T1, M13b.stage3, M13b.T5, V4.T1.3, V3.margin, M31.T3, M51.T2.hard_rivals and
# M52.economy_2100. New rows for misses on main too or seed luck (rules 3 and 4): V1.30, V4.T2,
# V5.T1.cloud_first, M51.T1.ev_maker, M13b.T3, M17.T3 and M24.T3
# (docs/tasks/M67-v7-balance-and-polish.md, decisions 6-8).
# M68 (v8 balance pass one, sub-task 6): every row re-read on M68's code (branch nightly
# 49140906719 and weekly 49140909165 on db5266d, local runs) and either closed (met) or carried
# in v8 with its reading, bounds unchanged. Closed: V1, V1.30, V2.wins, V4.T1.1, V4.T4,
# V5.T1.cloud_first, M13b.T3, M17.T3, M17.T5, M19.T1, M21.T3, M24.T3 and M46.listed_capital
# (docs/tasks/M68-v8-balance-pass-one.md, Decisions made).
# M71 (Reece, 2026-12-20): P20's fix (a listed company raises no private round or SAFE) took the
# scripts' post-IPO down rounds away; M24.T3 reopened, M10.T2 and M10d.blitzscale added at M71's
# readings, owned by v8 (docs/tasks/M71-the-game-tells-you-what-matters.md, Decisions made).
# M71r-A (review 12 ruling 1): M13b.T5 reopened at its reading, red on main too; M27.T1 bounded
# at its reading, inside main's.
BALANCE: Final = "v8"
KNOWN_MISSES: Final[tuple[KnownMiss, ...]] = (
    KnownMiss(
        target="V3.ai",  # docs/formulas.md 30.7 V3's AI arm: integrator_ai +3 to +10 points
        owner=BALANCE,  # M68: carried in v8 (earlier M67, M61, M57, M43, M23, M28)
        # score: minus the margin gap (larger is worse); known while the AI integrator is no
        # more than 2 points below ai_regions (product manager, 2026-11-07)
        worse_than=0.02,
        reason="M68: -0.1 pts (score 0.001, a local run of weekly-v1to4's ten-year table on "
        "1b47e56; M67 -0.1): own GPU capacity costs about spot at full use, so integrator_ai "
        "builds none, and compute is about 10% of its year-10 revenue",
    ),
    KnownMiss(
        target="I1",  # docs/formulas.md 43 I1: full_integrator margin - devices_regions, +3 to +10
        owner=BALANCE,  # M68: carried in v8 (earlier M67, M61, M57, M43, M28)
        # score: minus the margin gap at year 30; known while the gap is at least -1.0 points
        # (M46: was -2.0; M57: -1.5 -> -1.0)
        worse_than=0.01,
        reason="M68: -0.3 pts at year 30 (weekly 49140909165; M67 -0.1): cost of goods is a small "
        "share of a 2039 group's revenue, so an own fab cannot move the margin",
    ),
    KnownMiss(
        target="M22.T2.variant",  # formulas 39.4 T2: revenue lost with a variant 5-15%, every seed
        owner=BALANCE,  # M68: carried in v8 (earlier M67, M61, M57, M43a decision 10)
        # score: the largest seed's loss; known while at most 21.5% (M46: was 22%, then 21%;
        # M54: 21.5%, PM ruling 2026-11-26)
        worse_than=0.215,
        reason="M68: 10.6-21.0% (nightly 49140906719, unchanged since M57): one seed out; the "
        "chip markets the variant sells into follow cloud and servers. M54 currencies: East Asia's "
        "2022-23 exchange rates lift every seed by 0.16-0.17 points (PM ruling 2026-11-26)",
    ),
    KnownMiss(
        target="V4.T2",  # formulas 51 T2: no v4 strategy wins more than 4 of 10
        owner=BALANCE,  # M68: carried in v8 (M67 reopened it; M61 closed it at 2, 2 and 4)
        # score: the most wins of one v4 strategy out of 10; known at the reading (M71r-A,
        # review 12 R12-45: 6 -> 5, M68's reading)
        worse_than=5.0,
        reason="M68: litho_bet 5 of 10 on seeds 1-10 and 21-30, 4 on 11-20 (weekly 49140909165); "
        "M67 6, 3 and 6; main litho_bet 6 on seeds 21-30, 3 on the others (weekly 48479223395): "
        "red on main too (rule 3)",
    ),
    KnownMiss(
        target="V5.T1.ev_integrator",  # formulas 49 T1: ev_integrator / full_integrator 0.9-1.4x
        owner=BALANCE,  # M68: carried in v8 (M61: red on main too, carried by Reece's decision)
        # score: 1.15 - ratio below 1.15, an overshoot never known (M71r-A, R12-45: signed);
        # known at M68's reading, 0.80x as printed (0.795x: 0.355; M61's 0.705x before)
        worse_than=0.355,
        reason="M68: 0.80-0.93x over the six shards (weekly 49140909165; M67 0.77-0.93x; main "
        "0.78-0.87x, weekly 48479223395): the car line adds about $1B of 2039 revenue while its "
        "spend slows the group's other lines",
    ),
    KnownMiss(
        target="V5.T1.space_and_defence",  # formulas 56-57 T1: / devices_regions, 0.9-1.4x
        owner=BALANCE,  # M68: carried in v8 (M61: red on main too, carried by Reece's decision)
        # score: 1.15 - ratio below 1.15, an overshoot never known (M71r-A, R12-45: signed);
        # known down to 0.875x, main's worst shard as printed (0.88x; M61's bound 0.255 was
        # tighter than main's reading)
        worse_than=0.275,
        reason="M68: 0.88x on one shard (c2, seeds 26-30), 0.97-1.15x on the others (weekly "
        "49140909165); main 0.88x on one shard, 0.95-1.07x on the others (weekly 48479223395): "
        "seed variance at the band's floor, red on main too (rule 3)",
    ),
    KnownMiss(
        target="M50.T2.rounds",  # formulas 60.3 T2: crisis rounds closed per attempt, >= 40% fewer
        owner=BALANCE,  # M68: carried in v8 (M61: red on main too, carried by Reece's decision)
        # score: 40% less the drop; known at M67r-A's reading (a 33.3% rise: score 0.7333; M61:
        # 0.474)
        worse_than=0.7334,
        reason="M68: a 33.3% rise (score 0.733, nightly 49140906719, as M67r-A's 4/21 against "
        "11/77), while expected term sheets fall 42% and V_base 36%: too few attempts in the "
        "crisis window to measure",
    ),
    KnownMiss(
        target="M50.T2.failures",  # formulas 60.3 T2: short-runway startups fail >= 2x as often
        owner=BALANCE,  # M68: carried in v8 (M67r-B)
        # score: 2x less the ratio; known at M67r-A's reading on seeds 1-10 (0x: 2.0; M57:
        # 1.724 on seeds 11-40). Unmeasurable (no failure in the calm window) fails: ruling 7
        worse_than=2.0,
        reason="M68: 0x on seeds 1-10 (score 2.0, nightly 49140906719; 0/14 against 2/5, as "
        "M67r-A) and 0.286x on seeds 1-30 at M67 (rounds 0.467 there): too few failures in either "
        "window",
    ),
    KnownMiss(
        target="M54.T5",  # formulas 64.6 T5: an 80% hedge cuts yearly profit's spread >= 15%
        owner=BALANCE,  # M68: carried in v8 (M54 decision 13, PM ruling 2026-11-26)
        # score: the shortfall, 15% less the median cut; known at M67r-A's reading (12.785%:
        # 0.02215; M61: while the median cut is >= 14%)
        worse_than=0.02216,
        reason="M68: 12.8% median on seeds 1-10 (nightly 49140906719, as M67r-A; M61 14.3%) with "
        "24-month forwards (ADR-0025 amendment): a year's total already averages a year of rates",
    ),
    # M51 decision 9 (Reece, 2026-11-25): two of 63.4 target 2's rules carried; their readings
    # bound them. score: 10% less the rule's drop of the median score
    KnownMiss(
        target="M51.T2.no_acquisitions",
        owner=BALANCE,  # M68: carried in v8
        worse_than=0.10,  # M71r-A (R12-45): at M68's reading, no drop (M51: 0.13, a 3% rise)
        reason="M68: a 0.0% drop (569.0 both, acquirer; nightly 49140906719): the acquirer, which "
        "buys only startups with revenue for at most 10% of its cash, scores no lower without "
        "acquisitions (M51 decision 9)",
    ),
    KnownMiss(
        target="M51.T2.no_automation",
        owner=BALANCE,  # M68: carried in v8
        worse_than=0.10,  # no drop (569.5 both on M51; 567.5 both on M67, ceo)
        reason="M68: a 0.0% drop (569.0 both, ceo; nightly 49140906719): the CEO script's score "
        "does not show its automation (M51 decision 9)",
    ),
    KnownMiss(
        target="M51.T1.ev_maker",  # formulas 63.4 T1: the sensible script wins 3-8 of 10
        owner=BALANCE,  # M68: carried in v8 (M67: new, rule 3)
        # score: wins beyond the band (or passive wins beyond 2); known at the reading (9 of 10)
        worse_than=1.0,
        reason="M68: the sensible script wins ev_maker on 9 of 10 seeds (nightly 49140906719); "
        "main 9 of 10 too (nightly 48479220388): red on main too (rule 3)",
    ),
    # M72 (sub-task 5): M50b's and M50c's targets were printed with no test until M72's
    # tests/balance/test_m72_early_starts.py; their carried misses (M50b decision 9, M50c
    # decisions 12-13) are red on main too (rule 3) and bounded at M72's reading
    # (docs/tasks/M72-a-believable-world.md, Decisions made)
    KnownMiss(
        target="M50b.T2.goal",  # formulas 60.7 T2 (M51's band): Survive the bust won 3-8 of 10
        owner=BALANCE,  # M72: new (M50b decision 9 carried it with no row)
        worse_than=2.0,  # score: wins beyond the band; the reading, 10 of 10
        reason="M72: the sensible plan meets Survive the bust's goal on 10 of 10 seeds (local "
        "m50b.report on m72-world); main 10 of 10 too: red on main too (rule 3)",
    ),
    KnownMiss(
        target="M50c.T1.rivals_2000",  # formulas 60.11 T1: named rivals, 1995 over 2000, 0.7-1.3x
        owner=BALANCE,  # M72: new (M50c decision 12 carried it with no row)
        worse_than=1.471,  # score: distance outside the band; the reading, 2.771x
        reason="M72: 2.771x (local m50c.report on m72-world); main 2.824x (M50c decision 12: "
        "five years of rival entry abroad from 1995 positions)",
    ),
    KnownMiss(
        target="M50c.T1.rivals_2008",  # formulas 60.11 T1: named rivals, 1995 over 2008, 0.7-1.3x
        owner=BALANCE,  # M72: new (M50c decision 12 carried it with no row)
        worse_than=0.113,  # score: distance outside the band; the reading, 1.413x
        reason="M72: 1.413x (local m50c.report on m72-world); main 1.453x",
    ),
    KnownMiss(
        target="M50c.T3",  # formulas 60.11 T3: the loss-making 1999 lister fails on >= 6/10
        owner=BALANCE,  # M72: new (M50c decision 13 carried it with no row)
        worse_than=6.0,  # score: failures short of 6; the reading, 0 of 10
        reason="M72: 0 of 10 listers fail by 2002 (branch nightly 50757073177, M71r-A and M71 "
        "merged in; 1 of 10 before them); main 0 of 10 too: the bust closes capital, not "
        "customers (M50c decision 13)",
    ),
    # M72 (sub-task 6): misses after M72's wage index and dated world, re-measured as Reece ruled
    # (index all wages, re-tune, and record what misses), bounded at M72's reading
    KnownMiss(
        target="M70.T2",  # formulas 69.10 T2: a weak scout's top pick below the pool median >= 30%
        owner=BALANCE,  # M72: new
        worse_than=0.066,  # score: the share short of 30%; the reading, 11 of 47 months (23%)
        reason="M72: 23% of 47 months on seeds 1-10 (branch nightly 50680812546 on c115048f); "
        "main 34%. Seeds 11-40 miss on both: main 21%, branch 16%. M72's dated wages and rivals "
        "change the pool the scout reads; the cause within it is not isolated",
    ),
    KnownMiss(
        target="M26.T2",  # formulas 37.6 T2: known founders' 5-year survival >= 1.3x blind
        owner=BALANCE,  # M72: new
        worse_than=0.371,  # score: 1.3 less the ratio; the reading, 0.93x
        reason="M72: 0.93x on seeds 1-10, 22% of 60 known against 23% of 60 blind (branch "
        "nightly 50680812546 on c115048f); main 1.31x. Seeds 11-40 miss on both: main 1.26x, "
        "branch 1.17x. M72's dated wages and rivals change the backed startups' games; the "
        "cause within them is not isolated",
    ),
    # M72 with M71r-A and M71 merged in (Reece, 2026-12-21: rows for the guards that pass on
    # main and miss on the merge; branch nightly 50757073177, main nightly 50757132399)
    KnownMiss(
        target="M8.support",  # formulas 18.9 target 3: support seats lift ARR >= 1.08x
        owner=BALANCE,  # M72: new
        worse_than=0.0035,  # score: the ratio short of 1.08; the reading, 1.0765x
        reason="M72: 1.0765x (branch nightly 50757073177 on 0930108d, M71r-A and M71 merged "
        "in); main 1.086x (nightly 50757132399 on 082ea249). Seeds 11-40 not read",
    ),
    KnownMiss(
        target="M11.T2",  # formulas 21.8 T2: research / steady median ARR net of research >= 1.10
        owner=BALANCE,  # M72: new
        worse_than=0.0021,  # score: the ratio short of 1.10; the reading, 1.0979x
        reason="M72: 1.0979x net (gross 1.12; branch nightly 50757073177 on 0930108d); main "
        "1.12x net (nightly 50757132399). Seeds 11-40 not read",
    ),
    KnownMiss(
        target="M24.T3",  # formulas 32.7 T3: blitzscale's top trait reckless or ruthless, >= 6/10
        owner=BALANCE,  # M71: reopened in v8 (M68 closed it at 6 of 10)
        # score: 6 less the count; known at M71's reading (1 of 10: 5.0)
        worse_than=5.0,
        reason="M71: blitzscale 1 of 10 (nightly 50582728617; main 6 of 10, nightly 50470449949): "
        "the script's Reckless came from private down rounds raised after its IPO, which P20's fix "
        "refuses; with only fundraising.listed_problem switched off the branch reads 6 of 10",
    ),
    KnownMiss(
        target="M10.T2",  # formulas 20.5 T2: debt saves the founder >= 5 points of dilution
        owner=BALANCE,  # M71: new in v8 (M68: seed luck at 4.92 points, no row; M71r-A met it)
        # score: 5 less the points saved; known at M71's reading with M71r-A (+0.965: 4.035)
        worse_than=4.035,
        reason="M71: +0.97 points on M71 merged with M71r-A (local run of m10.run, seeds 1-10; "
        "+1.9 before M71r-A, nightly 50582728617); main +5.4 (M71r-A). The equity script no "
        "longer dilutes through private rounds after listing (P20's fix)",
    ),
    KnownMiss(
        target="M10d.blitzscale",  # formulas 15.7 target 6: 0.5-1.5 staff a year to rivals
        owner=BALANCE,  # M71: new in v8 (M71r-A read 0.55)
        # score: distance outside the band; known at M71's reading (0.4235 a year: 0.0765)
        worse_than=0.0765,
        reason="M71: blitzscale 0.42 staff a year (nightly 50697252329, local run the same; main "
        "0.55, M71r-A). Seed 5 alone moves (0.41 against 0.55): with only "
        "fundraising.listed_problem switched off it reads 0.55, as main (P20's fix)",
    ),
    # M71r-A (review 12 ruling 1: "red by decision" ends): 27.5 target 5, red on main since M68
    # with no row. M10 T2 (+5.4 points) and M27 40.10 T1 (1.02x) are met on M71r-A's branch.
    # The ruling names M73 as the owner after M71r-A; the roadmap calls it v8's balance pass
    KnownMiss(
        target="M13b.T5",  # formulas 27.5 T5: the first-mover window adds 25-60%, >= 7 seeds
        owner=BALANCE,
        worse_than=-6.0,  # score: minus the seeds in the band; known at the reading, 6 of 10
        reason="M71r-A: 6 of 10 seeds (branch nightly 50586323384); main 6 of 10 too (nightly "
        "50470449949): red on main since M68 (M67 read 7), rule 3",
    ),
    KnownMiss(
        target="E2.morale",  # balance-targets E2: events move morale within 3 points, every seed
        owner=BALANCE,
        worse_than=4.05,  # score: the worst seed's |morale effect|; known at the reading
        reason="M71r-A: seed 7 +4.05 points on seeds 1-10 (main: every seed within 3). Seed "
        "variance in a four-person company, where one leaver moves the average by about 5 "
        "points: over seeds 11-40 the branch misses 1 of 30 (seed 38, +6.96) and main 1 of 30 "
        "(seed 32, +3.05). The earn-and-burn script renews no contract, and since M71r-A an "
        "overdue contract raises the leaving chance (review 12 item 9)",
    ),
    KnownMiss(
        target="M27.T1",  # formulas 40.10 T1: automated spread / steady_regions ARR, 0.85-1.2x
        owner=BALANCE,
        # score: the distance outside the band; known at M72's reading (1.4710x: 0.2711; M71r-A
        # 1.228x: 0.0277), moved by Reece's decision (2026-12-21)
        worse_than=0.2711,
        reason="M72: 1.471x with M71r-A and M71 merged in (branch nightly 50757073177 and a "
        "local run on 0930108d); main 1.227x (nightly 50757132399). M71r-A (ruling 1): 1.228x "
        "(branch nightly 50643496903 on a10df5ea; main then 1.356x). It read 1.02x while rivals' "
        "poach premium was 0.15 and the arms lost seat holders they never countered; with offers "
        "3% above pay and leave_penalty -0.5 the renewals-only spread arm keeps more of its seats",
    ),
)

Verdict = Literal["ok", "printed", "known", "fail"]


@dataclass(frozen=True, slots=True)
class Reading:
    """A target a plain test asserts, judged like a report Row (M43a: M13, M13b, M22)."""

    target: str
    ok: bool
    score: float
    detail: str = ""


class _Judged(Protocol):
    @property
    def target(self) -> str: ...
    @property
    def ok(self) -> bool | None: ...
    @property
    def score(self) -> float | None: ...


def known_miss(target: str) -> KnownMiss | None:
    return next((k for k in KNOWN_MISSES if k.target == target), None)


def verdict(row: _Judged) -> Verdict:
    """ok, printed only, a known miss within its bound, or a failure."""
    if row.ok is None:
        return "printed"
    if row.ok:
        return "ok"
    known = known_miss(row.target)
    if known is not None and row.score is not None and row.score <= known.worse_than:
        return "known"
    return "fail"


def known_text(rows: Iterable[_Judged]) -> str:
    """The xfail message for the known misses among `rows`, each with its reading (M67r-B,
    review 11 ruling 8: CI's parallel runs drop the printed table, so the message carries the
    number every row is re-read from)."""
    out = []
    for r in rows:
        k = known_miss(r.target)
        if k is not None and verdict(r) == "known":
            out.append(
                f"KNOWN MISS ({k.owner}): {r.target} score {r.score:.3f} "
                f"(bound {k.worse_than:g}): {k.reason}"
            )
    return "; ".join(out)
