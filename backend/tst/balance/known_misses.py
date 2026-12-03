"""Recorded known misses of the balance targets (docs/balance-targets.md, "Known misses"): the
one list read by tools/balance_runner.py (`make balance`, CI's nightly "balance" job) and by
the nightly pytest balance tests (their xfail).

A known miss names its target, the milestone that owns the fix and a "worse than" bound on
the target's score. A miss within the bound prints KNOWN MISS (<owner>) and does not fail the
job; a miss beyond it, or a miss of any target not listed, still fails.
"""

from __future__ import annotations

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
RIVALS: Final = "M62"
BALANCE: Final = "M67"
KNOWN_MISSES: Final[tuple[KnownMiss, ...]] = (
    KnownMiss(
        target="V3.ai",  # docs/formulas.md 30.7 V3's AI arm: integrator_ai +3 to +10 points
        owner=BALANCE,  # M61: from v7 (earlier M57, M43, M23, M28)
        # score: minus the margin gap (larger is worse); known while the AI integrator is no
        # more than 2 points below ai_regions (product manager, 2026-11-07)
        worse_than=0.02,
        reason="M61: within its bound on weekly 46791286162 (M57: +0.0 pts, 47.2% each, "
        "seeds 1-10); own GPU capacity costs about spot at full use, so integrator_ai builds "
        "none, and compute is about 10% of its year-10 revenue: M67's cost pass",
    ),
    KnownMiss(
        target="V5.cells",  # 30.7 V5: >= 75% of (run, category, decade after 2020) cells
        owner=RIVALS,  # M61: from v7 (earlier M57, M43, M23, M28)
        # score: the empty share; known while at most 31.3% empty (M46: 40% -> 30%; M61: 30%
        # -> 31.3%, research_heavy's reading, on main too: Reece, 2026-12-02)
        worse_than=0.313,
        reason="M61: 73% of 120 (steady_regions) and 69% of 96 (research_heavy; 69% on main, "
        "weekly 46269094959), counting only the categories startups are founded in; "
        "long-lived startups hold rivals.startup.max_alive's places (raising it to 9-10 fills "
        "the cells but lifts V4): M62's rival founding",
    ),
    KnownMiss(
        target="V5.cats",  # 30.7 V5: no category misses a decade in more than 2 of 10 runs
        owner=RIVALS,  # M61: from v7 (earlier M57, M43, M23, M28)
        # score: the most runs a category-decade is empty in, as a share; known up to 65%
        # (M46: was 70%)
        worse_than=0.65,
        reason="M61: consumer_apps and cybersecurity 2020s empty in 5 of 8 research_heavy "
        "runs (62.5%), cybersecurity 2020s in 5 of 10 steady_regions runs: as V5.cells",
    ),
    KnownMiss(
        target="I1",  # docs/formulas.md 43 I1: full_integrator margin - devices_regions, +3 to +10
        owner=BALANCE,  # M61: from v7 (earlier M57, M43, M28)
        # score: minus the margin gap at year 30; known while the gap is at least -1.0 points
        # (M46: was -2.0; M57: -1.5 -> -1.0)
        worse_than=0.01,
        reason="M61: -0.3 pts at year 30 (weekly 46791286162, as main after M57r): cost of "
        "goods is a small share of a 2039 group's revenue, so an own fab cannot move the margin",
    ),
    KnownMiss(
        target="V4.T4",  # formulas 51 T4: the 2032 capacity live >= 12 months earlier
        owner=BALANCE,  # M61: from v7 (earlier M57, M43, M35b)
        # score: minus the median paired gap; known while the hyperscaler is never later
        worse_than=0.0,
        reason="M61: +0 months on seeds 1-10, 11-20 and 21-30 (weekly 46791286162; 22 and 62 "
        "on two seeds): grid power rarely binds before 2032, so both scripts' capacity goes "
        "live together",
    ),
    KnownMiss(
        target="M13b.T1",  # formulas 27.5 T1: a new product and region on >= 7 of 10 seeds
        owner=BALANCE,  # M61: from v7 (earlier M57, M43a decision 10)
        # score: minus the seeds; known while at least 6 of 10
        worse_than=-6.0,
        reason="M61: 6/10 (nightly 46791283425; main 7/10 before M43a): AI models' D0 x0.19 "
        "leaves about 5x fewer AI customers in the era window",
    ),
    KnownMiss(
        target="M22.T2.variant",  # formulas 39.4 T2: revenue lost with a variant 5-15%, every seed
        owner=BALANCE,  # M61: from v7 (earlier M57, M43a decision 10)
        # score: the largest seed's loss; known while at most 21.5% (M46: was 22%, then 21%;
        # M54: 21.5%, PM ruling 2026-11-26)
        worse_than=0.215,
        reason="M61: 10.6-21.0% (nightly 46791283425, unchanged since M57): one seed out; the "
        "chip markets the variant sells into follow cloud and servers. M54 currencies: East "
        "Asia's 2022-23 exchange rates lift every seed by 0.16-0.17 points (PM ruling "
        "2026-11-26)",
    ),
    KnownMiss(
        target="V4.T1.1",  # formulas 51 T1: platform_owner ARR / devices_regions, 0.90-1.40x
        owner=BALANCE,  # M61: from v7 (earlier M57, M43a decision 10)
        # score: |ratio - 1.15|; known down to 0.817x (M61: 0.85x -> M61's reading, on main
        # 0.76-0.79x: Reece, 2026-12-02)
        worse_than=0.333,
        reason="M61: 0.92x, 0.83x and 0.82x on seeds 1-10, 11-20 and 21-30 (main 0.76-0.79x "
        "on seeds 11-30) with M61's 15% store fee: the ceilings from 2026 and the long-run "
        "decay from 2030 act on the two strategies' markets differently",
    ),
    KnownMiss(
        target="V4.T1.3",  # formulas 51 T1: litho_bet ARR / full_integrator, 0.90-1.40x
        owner=BALANCE,  # M61: red on main too (rule 3), carried by Reece's decision
        # score: |ratio - 1.15|; known at M61's reading (0.893x)
        worse_than=0.257,
        reason="M61: 0.89x on seeds 1-10 (main 0.89x, weekly 46269094959), 1.02x and 1.03x on "
        "seeds 11-30: seed variance around the band's floor",
    ),
    KnownMiss(
        target="V5.T1.ev_integrator",  # formulas 49 T1: ev_integrator / full_integrator 0.9-1.4x
        owner=BALANCE,  # M61: red on main too (rule 3), carried by Reece's decision
        # score: |ratio - 1.15|; known at M61's reading (0.705x)
        worse_than=0.446,
        reason="M61: 0.76x, 0.70x, 0.88x and 1.03x on seeds 1-5, 6-10, 21-25 and 26-30, as "
        "main (weekly 46269094959): the car line adds about $1B of 2039 revenue while its "
        "spend slows the group's other lines (consumer apps $3.5B against $5.5B, seed 3)",
    ),
    KnownMiss(
        target="V5.T1.space_and_defence",  # formulas 56-57 T1: / devices_regions, 0.9-1.4x
        owner=BALANCE,  # M61: red on main too (rule 3), carried by Reece's decision
        # score: |ratio - 1.15|; known at M61's reading (0.896x)
        worse_than=0.255,
        reason="M61: 0.90x (0.896) on seeds 26-30, 0.95-1.04x on the other shards, as main "
        "(weekly 46269094959): seed variance at the band's floor",
    ),
    KnownMiss(
        target="M50.T2.rounds",  # formulas 60.3 T2: crisis rounds closed per attempt, >= 40% fewer
        owner=BALANCE,  # M61: red on main too (rule 3), carried by Reece's decision
        # score: 40% less the drop; known at M61's reading (a 7.4% rise: score 0.474)
        worse_than=0.474,
        reason="M61: 5/26 closed in Q4 2008-Q2 2009 against 12/67 in 2010 (a 7.4% rise; main "
        "-7%, nightly 46749348582), while expected term sheets fall 42% and V_base 36%: too "
        "few attempts in the crisis window to measure (M50's other T2 readings hold)",
    ),
    KnownMiss(
        target="M54.T5",  # formulas 64.6 T5: an 80% hedge cuts yearly profit's spread >= 15%
        owner=BALANCE,  # M61: from v7 (M54 decision 13, PM ruling 2026-11-26)
        # score: the shortfall, 15% less the median cut; known while the median cut is >= 14%
        worse_than=0.01,
        reason="M61: 14.3% median on seeds 1-10 (nightly 46791283425, as M57) with 24-month "
        "forwards (ADR-0025 amendment): a year's total already averages a year of rates",
    ),
    # M52 (Reece, 2026-11-26): 66.4 target 4's economy miss (its 2100 month closed by M60)
    KnownMiss(
        target="M52.economy_2100",  # tests/balance/test_m52_balance.py: 1,000x below int64
        owner=BALANCE,  # M61: from v7: mines' sales compounding after 2069 (no M52 key)
        # score: 2100 revenue x 1,000 / int64 (1 is the target); known up to 3 (333x below)
        worse_than=3.0,
        reason="M61: within its bound (nightly 46791283425; 352-461x below int64 on seeds 1-3 "
        "after M57r, score 2.85): commodity sales dominate; every value stays within int64",
    ),
    # M51 decision 9 (Reece, 2026-11-25): three of 63.4 target 2's rules carried; their
    # readings on M51 bound them. score: 10% less the rule's drop of the median score
    KnownMiss(
        target="M51.T2.hard_rivals",
        owner=RIVALS,  # M61: from v7: harder rivals are M62's rival strategies
        worse_than=0.09,  # a 1% drop on M51 (569.5 -> 562.5, steady_regions)
        reason="M61: within its bound (nightly 46791283425): the scripted players' score barely "
        "shows harder rivals (M51 decision 9)",
    ),
    KnownMiss(
        target="M51.T2.no_acquisitions",
        owner=BALANCE,  # M61: from v7
        worse_than=0.13,  # a 3% rise on M51 (553.0 -> 569.5, acquirer)
        reason="M61: within its bound (nightly 46791283425; a 0.4% rise in a local run, from "
        "3%): the acquirer, which now buys only startups with revenue for at most 10% of its "
        "cash, scores no lower without acquisitions (M51 decision 9)",
    ),
    KnownMiss(
        target="M51.T2.no_automation",
        owner=BALANCE,  # M61: from v7
        worse_than=0.10,  # no drop on M51 (569.5 both, ceo)
        reason="M61: within its bound (nightly 46791283425): the CEO script's score does not "
        "show its automation (M51 decision 9)",
    ),
    # M61 (Reece, 2026-12-01): research_heavy's founder value against 21.8 target 2. Every
    # research key that takes it to <= 4 wins (rnd.cap_points 50 -> 20, rnd.rate 0.3 -> 0.15)
    # also takes 21.8 target 2 (research pays >= 1.10x; 1.12x on main) below its band (1.01x)
    KnownMiss(
        target="V1",  # formulas 30.7 V1: no founder-played strategy wins more than 5 of 10
        owner=BALANCE,
        # score: the most wins of one strategy out of 10; known at M61's reading
        worse_than=6.0,
        reason="M61: research_heavy 6 of 10 (seeds 1-10; 18 of 30 on the weekly), its research "
        "lifting founder value 10-45% over steady_regions; closing it costs 21.8 target 2",
    ),
    KnownMiss(
        target="V2.wins",  # formulas 30.7 V2: research_heavy wins at most 4 of 10
        owner=BALANCE,
        # score: research_heavy's wins out of 10; known at M61's reading
        worse_than=6.0,
        reason="M61: 6 of 10 at a 1.35x ARR ratio (V2's band holds), as V1",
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
