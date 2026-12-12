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
BALANCE: Final = "v8"
KNOWN_MISSES: Final[tuple[KnownMiss, ...]] = (
    KnownMiss(
        target="V3.ai",  # docs/formulas.md 30.7 V3's AI arm: integrator_ai +3 to +10 points
        owner=BALANCE,  # M67: to v8 (earlier M61, M57, M43, M23, M28)
        # score: minus the margin gap (larger is worse); known while the AI integrator is no
        # more than 2 points below ai_regions (product manager, 2026-11-07)
        worse_than=0.02,
        reason="M67: -0.1 pts (score 0.001, weekly 48716110469; M57 +0.0): own GPU capacity "
        "costs about spot at full use, so integrator_ai builds none, and compute is about 10% "
        "of its year-10 revenue",
    ),
    KnownMiss(
        target="I1",  # docs/formulas.md 43 I1: full_integrator margin - devices_regions, +3 to +10
        owner=BALANCE,  # M67: to v8 (earlier M61, M57, M43, M28)
        # score: minus the margin gap at year 30; known while the gap is at least -1.0 points
        # (M46: was -2.0; M57: -1.5 -> -1.0)
        worse_than=0.01,
        reason="M67: -0.1 pts at year 30 (weekly 48716110469; M61 -0.3): cost of goods is a "
        "small share of a 2039 group's revenue, so an own fab cannot move the margin",
    ),
    KnownMiss(
        target="V4.T4",  # formulas 51 T4: the 2032 capacity live >= 12 months earlier
        owner=BALANCE,  # M67: to v8 (earlier M61, M57, M43, M35b)
        # score: minus the median paired gap; known while the hyperscaler is never later
        worse_than=0.0,
        reason="M67: +0 months on seeds 1-10, 11-20 and 21-30 (weekly 48716110469; 48 and 60 "
        "on two seeds): grid power rarely binds before 2032, so both scripts' capacity goes "
        "live together",
    ),
    KnownMiss(
        target="M22.T2.variant",  # formulas 39.4 T2: revenue lost with a variant 5-15%, every seed
        owner=BALANCE,  # M67: to v8 (earlier M61, M57, M43a decision 10)
        # score: the largest seed's loss; known while at most 21.5% (M46: was 22%, then 21%;
        # M54: 21.5%, PM ruling 2026-11-26)
        worse_than=0.215,
        reason="M67: 10.6-21.0% (nightly 48716107256, unchanged since M57): one seed out; the "
        "chip markets the variant sells into follow cloud and servers. M54 currencies: East "
        "Asia's 2022-23 exchange rates lift every seed by 0.16-0.17 points (PM ruling "
        "2026-11-26)",
    ),
    KnownMiss(
        target="V4.T1.1",  # formulas 51 T1: platform_owner ARR / devices_regions, 0.90-1.40x
        owner=BALANCE,  # M67: to v8 (earlier M61, M57, M43a decision 10)
        # score: |ratio - 1.15|; known down to 0.745x, main's worst shard as printed (0.75x on
        # seeds 21-30, weekly 48479223395; M61's bound 0.333 was tighter than main's reading)
        worse_than=0.405,
        reason="M67: 0.89x, 0.91x and 0.79x on seeds 1-10, 11-20 and 21-30 (weekly "
        "48716110469); main 0.81x, 0.92x and 0.75x (weekly 48479223395): red on main too "
        "(rule 3), the ceilings from 2026 and the long-run decay from 2030 acting on the two "
        "strategies' markets differently",
    ),
    KnownMiss(
        target="V4.T2",  # formulas 51 T2: no v4 strategy wins more than 4 of 10
        owner=BALANCE,  # M67: reopened (M61 closed it at 2, 2 and 4)
        # score: the most wins of one v4 strategy out of 10; known at the reading (6)
        worse_than=6.0,
        reason="M67: litho_bet 6 of 10 on seeds 1-10 and 21-30, 3 on 11-20 (weekly "
        "48716110469); main litho_bet 6 on seeds 21-30, 3 on the others (weekly 48479223395): "
        "red on main too (rule 3)",
    ),
    KnownMiss(
        target="V5.T1.ev_integrator",  # formulas 49 T1: ev_integrator / full_integrator 0.9-1.4x
        owner=BALANCE,  # M67: to v8 (M61: red on main too, carried by Reece's decision)
        # score: |ratio - 1.15|; known at M61's reading (0.705x)
        worse_than=0.446,
        reason="M67: 0.77-0.93x over the six shards (weekly 48716110469; main 0.78-0.87x, weekly "
        "48479223395): the car line adds about $1B of 2039 revenue while its spend slows the "
        "group's other lines",
    ),
    KnownMiss(
        target="V5.T1.space_and_defence",  # formulas 56-57 T1: / devices_regions, 0.9-1.4x
        owner=BALANCE,  # M67: to v8 (M61: red on main too, carried by Reece's decision)
        # score: |ratio - 1.15|; known down to 0.875x, main's worst shard as printed (0.88x;
        # M61's bound 0.255 was tighter than main's reading)
        worse_than=0.275,
        reason="M67: 0.88x on one shard, 0.90-1.05x on the others (weekly 48716110469); main "
        "0.88x on one shard, 0.95-1.07x on the others (weekly 48479223395): seed variance at the "
        "band's floor, red on main too (rule 3)",
    ),
    KnownMiss(
        target="V5.T1.cloud_first",  # formulas 49 T1: cloud_first / cloud_first_grid, 0.9-1.4x
        owner=BALANCE,  # M67: new (rule 3)
        # score: |ratio - 1.15|; known down to 0.685x, main's worst shard as printed (0.69x)
        worse_than=0.465,
        reason="M67: 0.71x on one shard, 0.96-1.09x on the others (weekly 48716110469); main "
        "0.69x and 0.82x on two shards, 0.99-1.03x on the others (weekly 48479223395): one "
        "shard's grid arm outgrows it, red on main too (rule 3)",
    ),
    KnownMiss(
        target="M50.T2.rounds",  # formulas 60.3 T2: crisis rounds closed per attempt, >= 40% fewer
        owner=BALANCE,  # M67: to v8 (M61: red on main too, carried by Reece's decision)
        # score: 40% less the drop; known at M67r-A's reading (a 33.3% rise: score 0.7333; M61:
        # 0.474)
        worse_than=0.7334,
        reason="M67: a 33.3% rise (score 0.733, nightly 48716107256, as M67r-A's 4/21 against "
        "11/77), while expected term sheets fall 42% and V_base 36%: too few attempts in the "
        "crisis window to measure",
    ),
    KnownMiss(
        target="M50.T2.failures",  # formulas 60.3 T2: short-runway startups fail >= 2x as often
        owner=BALANCE,  # M67: to v8 (M67r-B)
        # score: 2x less the ratio; known at M67r-A's reading on seeds 1-10 (0x: 2.0; M57:
        # 1.724 on seeds 11-40). Unmeasurable (no failure in the calm window) fails: ruling 7
        worse_than=2.0,
        reason="M67: 0x on seeds 1-10 (score 2.0, nightly 48716107256; M67r-A 0/14 against "
        "2/5) and 0.286x on seeds 1-30 (rounds 0.467 there): too few failures in either window",
    ),
    KnownMiss(
        target="M54.T5",  # formulas 64.6 T5: an 80% hedge cuts yearly profit's spread >= 15%
        owner=BALANCE,  # M67: to v8 (M54 decision 13, PM ruling 2026-11-26)
        # score: the shortfall, 15% less the median cut; known at M67r-A's reading (12.785%:
        # 0.02215; M61: while the median cut is >= 14%)
        worse_than=0.02216,
        reason="M67: 12.8% median on seeds 1-10 (nightly 48716107256, as M67r-A; M61 14.3%) "
        "with 24-month forwards (ADR-0025 amendment): a year's total already averages a year "
        "of rates",
    ),
    # M51 decision 9 (Reece, 2026-11-25): two of 63.4 target 2's rules carried; their readings
    # bound them. score: 10% less the rule's drop of the median score
    KnownMiss(
        target="M51.T2.no_acquisitions",
        owner=BALANCE,  # M67: to v8
        worse_than=0.13,  # a 3% rise on M51 (553.0 -> 569.5, acquirer)
        reason="M67: a 0.0% drop (567.5 both, acquirer; nightly 48716107256): the acquirer, "
        "which buys only startups with revenue for at most 10% of its cash, scores no lower "
        "without acquisitions (M51 decision 9)",
    ),
    KnownMiss(
        target="M51.T2.no_automation",
        owner=BALANCE,  # M67: to v8
        worse_than=0.10,  # no drop (569.5 both on M51; 567.5 both on M67, ceo)
        reason="M67: a 0.0% drop (567.5 both, ceo; nightly 48716107256): the CEO script's "
        "score does not show its automation (M51 decision 9)",
    ),
    KnownMiss(
        target="M51.T1.ev_maker",  # formulas 63.4 T1: the sensible script wins 3-8 of 10
        owner=BALANCE,  # M67: new (rule 3)
        # score: wins beyond the band (or passive wins beyond 2); known at the reading (9 of 10)
        worse_than=1.0,
        reason="M67: the sensible script wins ev_maker on 9 of 10 seeds (nightly 48716107256); "
        "main 9 of 10 too (nightly 48479220388): red on main too (rule 3)",
    ),
    # M61 (Reece, 2026-12-01): research_heavy's founder value against 21.8 target 2. Every
    # research key that takes it to <= 4 wins (rnd.cap_points 50 -> 20, rnd.rate 0.3 -> 0.15)
    # also takes 21.8 target 2 (research pays >= 1.10x; 1.12x on main) below its band (1.01x)
    KnownMiss(
        target="V1",  # formulas 30.7 V1: no founder-played strategy wins more than 5 of 10
        owner=BALANCE,  # M67: to v8
        # score: the most wins of one strategy out of 10; known at M61's reading
        worse_than=6.0,
        reason="M67: research_heavy 6 of 10 (seeds 1-10, weekly 48716110469; as M61), its "
        "research lifting founder value over steady_regions; closing it costs 21.8 target 2",
    ),
    KnownMiss(
        target="V1.30",  # formulas 30.7 V1: at least 4 strategies win once over 30 seeds
        owner=BALANCE,  # M67: new (Reece, 2026-12-12: carried to v8 at its reading)
        # score: 4 less the strategies with a win; known at the reading (3: 1.0)
        worse_than=1.0,
        reason="M67: 3 (steady_regions 10, research_heavy 17, acquirer 3; weekly 48716110469 and "
        "a local run the same) against main's 4 (integrator 4, research_heavy 13): the v7 "
        "sensible player lowers integrator's median founder value 5.1% and raises "
        "research_heavy's 3.2%, so integrator wins none; no step part alone moves it",
    ),
    KnownMiss(
        target="V2.wins",  # formulas 30.7 V2: research_heavy wins at most 4 of 10
        owner=BALANCE,  # M67: to v8
        # score: research_heavy's wins out of 10; known at M61's reading
        worse_than=6.0,
        reason="M67: 6 of 10 (weekly 48716110469) with V2's ARR ratio in its band, as V1",
    ),
    KnownMiss(
        target="M46.listed_capital",  # M46 sub-task 1: the planner's 10-year ARR >= 5% higher
        owner=BALANCE,  # M67: to v8
        # score: 5% less the paired lift; known at M62's reading of main (0.01918: 0.0309)
        worse_than=0.0309,
        reason="M67: a 4.5% lift (score 0.005, nightly 48716107256; M62 1.9%): 120 months from "
        "2010, before rivals' strategies start",
    ),
    KnownMiss(
        target="M13b.T3",  # formulas 27.5 T3: score-15 executives' hit rate +10 points or more
        owner=BALANCE,  # M67: new (rule 4, seed luck)
        # score: 10 points less the gap; known at the reading (-3.3 points: 0.1334)
        worse_than=0.1334,
        reason="M67: -3 points (67% against 70% of about 25 scored pitches, nightly 48716107256; "
        "main +25); seeds 11-40 +26.9 points (main +20.9): seed luck (rule 4)",
    ),
    KnownMiss(
        target="M17.T3",  # formulas 33.6 T3: hedging pays >= 3 points of 2022 margin, every seed
        owner=BALANCE,  # M67: new (rule 4, seed luck)
        # score: 3 points less the smallest seed's gap; known at the reading (seed 3's 2.93)
        worse_than=0.00075,
        reason="M67: 2.93 points on seed 3, 3.1-3.4 on the others (nightly 48716107256; main "
        "3.04 on seed 3); seeds 11-40: 5 seeds under 3 points, the lowest 0.33 (main 4 and "
        "0.34): seed luck on 1-10, red on main over 11-40 (rules 3 and 4)",
    ),
    KnownMiss(
        target="M17.T5",  # formulas 33.6 T5: every good shocked on 6-10 of 10 seeds after 2025
        owner=BALANCE,  # M67: to v8
        # score: 6 less the fewest seeds; known at M67r-A's reading (germanium 5 of 10)
        worse_than=1.0,
        reason="M67: germanium shocked on 5/10 seeds, every other good on 7-10 (nightly "
        "48716107256, as M67r-A)",
    ),
    KnownMiss(
        target="M19.T1",  # formulas 35.6 T1: the median mine IRR 10-20%
        owner=BALANCE,  # M67: to v8
        # score: 10% less the median; known at M67r-A's reading (9.760%: 0.00240)
        worse_than=0.00241,
        reason="M67: 9.76% median IRR (score 0.002, nightly 48716107256, as M67r-A)",
    ),
    KnownMiss(
        target="M21.T3",  # formulas 38.5 T3: an edge fab's project IRR at 80% use above 12%
        owner=BALANCE,  # M67: to v8
        # score: 12% less the lowest seed's; known at M67r-A's reading (11.356%: 0.00644)
        worse_than=0.00645,
        reason="M67: 11.6%, 12.6% and 11.4% at 80% use on seeds 1-3 (score 0.006, nightly "
        "48716107256, as M67r-A)",
    ),
    KnownMiss(
        target="M24.T3",  # formulas 32.7 T3: blitzscale's top trait reckless/ruthless on >= 6
        owner=BALANCE,  # M67: new (rule 4, seed luck)
        # score: 6 less the seeds; known at the reading (4 of 10: 2.0)
        worse_than=2.0,
        reason="M67: 4 of 10 (nightly 48716107256; main 6); seeds 11-40 17 of 30 against main's "
        "18 of 30: seed luck (rule 4)",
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
