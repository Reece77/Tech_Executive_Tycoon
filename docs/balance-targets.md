# Balance targets (v1)

**Status: approved by Reece, 2026-10-30, with three changes** (success needs traction above the floor; founder value is the mean of turns 109–120; steady's standard bankruptcy band is 5–25%). Spec §16 asks for this file: target curves, a do-nothing strategy that fails, and no strategy winning more than 60% of seeds.

The balance runner (`make balance` or `tools/balance_runner.py`, nightly in CI; code in `backend/tst/balance/`) plays every strategy below on the same 10 seeds for 120 turns (10 years) and prints each target with its measured value. Targets T1–T3 are pass/fail for the nightly run; T4–T8 are bands, also checked. Anything outside a band is either tuned (only keys in `balance.yaml`) or brought back to Reece.

## Setup

| | |
| --- | --- |
| Seeds | 1–10 |
| Turns | 120 (January 2010 to December 2019) |
| Scenario | `ex_big_tech_founders` ($400,000): the middle scenario, where both bootstrapping and raising are plausible |
| Difficulty | `standard`; T5 also plays `easy` and `hard` |
| Events | on, written by `MockLLMAdapter`; open events are answered with their first choice (as in M6) |
| Hiring | through the real actions (job post or recruiter plan, interviews, offers at the candidate's ask), so hiring friction and energy count |

## Strategies (spec §16; v1 only, D3a)

Research-heavy, acquirer and vertical-integrator need v2 and v3 systems and are not played.

| Strategy | Product | People | Money | Marketing |
| --- | --- | --- | --- | --- |
| **do-nothing** | none | founder alone | none raised | none |
| **bootstrap-frugal** | one B2B SaaS product, launched as soon as allowed | founder + 1 engineer; an account executive at launch; then one more hire each time cash covers 12 months of costs, to at most 15 (Reece, M7a B1) | never raises | 10% of last month's revenue |
| **steady** | one product, a second at $5M ARR | founder + 5 (the M3a earn-and-burn team); grows so that runway stays above 18 months | seed at launch or when runway falls below 12 months, whichever comes first (Reece, M7a B3); Series A when its gate allows; best term sheet; bridges when offered | $10,000 a month, then 20% of revenue |
| **blitzscale** | one product, a second at Series A | 15 staff by month 12, then hires while runway is above 12 months | every round as soon as allowed (seed, A, B, and from M10d C and D: product manager, 2026-11-02), largest amount offered; bridges when offered | 40% of revenue, at least $25,000 a month |

Every strategy answers critical events with the first choice, sets prices at the category's reference price, and never fires anyone.

## Outcome measure

**Founder value** in a month = the founder's ownership × V_base (formulas.md §14.3, investors' base value, no bias or noise) + nothing for cash. A bankrupt company or a removed founder scores 0 from then on. Success and wins use the **mean founder value over turns 109–120** (Reece: the squared six-month growth in the multiple makes a single month noisy).

- A strategy **succeeds** on a seed when the game is still active at turn 120, the mean founder value over turns 109–120 is at least **3×** its turn-0 value, and **V_traction > V_floor at turn 120** (Reece: so the headcount floor alone can't make a success; a live product with 23 staff reaches 3× the start value with no revenue).
- A strategy **wins** a seed when it has the highest mean founder value over turns 109–120 on that seed (ties: nobody wins).

## Pass/fail targets

| # | Target | Why |
| --- | --- | --- |
| T1 | do-nothing fails on **10/10** seeds | spec §16. With no product it keeps the $2M floor value at best, so it never reaches 3× |
| T2 | no strategy wins more than **6/10** seeds | spec §16 |
| T3 | bootstrap-frugal, steady and blitzscale each succeed on at least **3/10** seeds | every v1 strategy should be a real option |

### Known misses (from 2026-11-05)

A known miss is a target that misses on `main` with a recorded owner and a bound, kept in one list, `backend/tst/balance/known_misses.py`. Both `tools/balance_runner.py` (`make balance`, CI's nightly "balance" job) and the nightly pytest balance tests (`test_known_misses`, its xfail) read it.
- **Within its bound,** the runner prints `MISS … KNOWN MISS (<owner>)` and doesn't fail the job, and pytest xfails it.
- **Beyond its bound,** or for any target not listed, a miss still fails.
- **If the target passes,** it prints `ok` (remove the entry when its owner fixes it).

| Target | Owner | Fails only if ("worse than") | Why |
| --- | --- | --- | --- |
| V3.ai (30.7 V3's AI arm, +3 to +10 points) | M43 (M43 sub-task 1: from the finished M28, earlier M23) | integrator_ai more than 2 points below ai_regions | +0.9 pts at year 10: an AI-models company is about $7M ARR in 2020 and its own GPU data centres save little (product manager, 2026-11-07) |
| V5.cells (≥ 75% of run × startup category × decade-after-2020 cells with a rival launch) | M43 (M43 sub-task 1: from the finished M28, earlier M23) | more than 40% of cells empty | 77% (steady_regions), 68% (research_heavy): about 11 startups a decade over 6 categories is about 1.8 launches per category-decade, e^-1.8 ≈ 17–20% empty by chance, and long-lived startups hold the 8 places (found_rate 0.05 with 12 places fell to 63%) |
| V5.cats (no category misses a decade in more than 2 of 10 runs) | M43 (M43 sub-task 1: from the finished M28, earlier M23) | a category-decade empty in more than 7 of 10 runs | as V5.cells |
| I1 (formulas §43: full_integrator margin − devices_regions at year 30, +3 to +10 points) | M43 (M43 sub-task 1: from the finished M28, earlier M23) | the gap below −2.0 points (the year-30 reading minus 2) | −0.0 points in M23b on the combined code (weekly 43381860624): subscriptions are 100% of both groups' 2039 revenue and cost of goods 0.2–0.3% (8–17% at year 20), so an own fab 23–24% cheaper a chip cannot move the margin; M28's supply-driven prices from 2026 change the fab's economics (product manager, 2026-11-12) |
| M13b.T1 (§27.5 T1, new product and region, >= 7 of 10) | M43 | fewer than 6 of 10 | 6/10 (main 7/10): AI models' D0 x0.19 |
| M22.T2.variant (§39.4 T2, revenue lost with a variant 5-15%) | M43 | over 22% on any seed | 10.5-20.8% (main 10.5-10.8%): the chip markets follow cloud and servers |
| V2.wins (§30.7 V2, research_heavy wins <= 4 of 10) | M43 | more than 5 of 10 | 5/10 (main <= 4): before 2026, M43a's recalibrations |
| V3.margin (§30.7 V3, integrator - steady_regions margin, -1 pt or more) | M43 | below -2.0 points | -1.4 pts (main passes) |
| V4.T1.1 (§51 T1, platform_owner / devices_regions 0.90-1.40x) | M43 | below 0.85x | 0.89x (main 0.99x): not traced |

T2 (closed by M15a: wins counted over the founder-played strategies, as V1), M37.money (closed by M43a: market ceilings, the largest value 1.48e16 cents by 2069 on seeds 1-4) and M10.T3 (closed: covenants re-measured as V7 with `debt.venture.covenant_burn_months` 2) left the list.


## Target curves (bands)

| # | Measure | Band |
| --- | --- | --- |
| T4a | Median months to a closed seed (steady; blitzscale) | steady 1–24 (Reece, M7a C1: 5 hires on $400k leave under 12 months of runway, so it raises at once); blitzscale 1–12 (Reece, M7a B2: its seed has no gate, so it raises at once) |
| T4b | Median months to a closed Series A (steady; blitzscale) | steady 24–60; blitzscale 12–36 |
| T4c | Median months to a closed Series B (blitzscale) | 30–72, reached on at least 4/10 seeds |
| T4d | Median months to IPO | not in v1 (IPO is v2); printed as "–" |
| T5 | Bankruptcy rate by 120 turns | steady: easy ≤ 10%, standard 0–25%, hard 0–70% (Reece, M7a C2: a cautious strategy that keeps 18 months of runway and retries its seed should survive); blitzscale standard 0–40% (Reece, M7a B3: reached by round gates and investor appetite, so it fails when traction lags, not by its script; 10–40% until M10d, re-banded by the product manager on 2026-11-02 once blitzscale raises Series C and D); bootstrap-frugal standard 0–50% (Reece, M7a C3: today's launch gates kept; bootstrappers win whenever they survive; 20–50% until M12a, re-banded by the product manager on 2026-11-02: 7% on seeds 11–40 on both main and the combined code; M15 decides whether bootstrapping should carry more risk) |
| T6 | Employee tenure (player staff, all strategies pooled) | median tenure of leavers 18–48 months; 10–25% of staff leave each year; at most 25% of hires leave in their first 12 months |
| T7 | Rival survival at turn 120 (do-nothing runs, so the player doesn't distort it) | incumbents: at least 10 of 12 in business on average; rival startups: 20–65% of those founded are alive 5 years later (20–60% until M10d; re-banded by the product manager on 2026-11-02: most startups are founded abroad, where markets are less served) |
| T8 | ARR at turn 120 (median per strategy) | printed only: bootstrap-frugal, steady and blitzscale should rank in that order on the median |

## Events (carried from M6, plus the two known issues)

E1 and E2 run on the M3a earn-and-burn script, so they are checked by `backend/tests/integration/test_event_balance.py` (nightly), not by the runner; the runner prints E3.

| # | Measure | Band |
| --- | --- | --- |
| E1 | §16.10 on the earn-and-burn script, 10 seeds × 120 turns | 1.0–1.6 events a month; at most one critical event in any 6 months; event cash within ±5% of revenue; at least 40 distinct templates |
| E2 | Events' effect on average morale | within ±3 points on **every** seed (seed 4 was +3.22 at M6) |
| E3 | Solo founder with no product (do-nothing, and bootstrap-frugal before launch), first 24 months | at least 10 distinct templates per run on average; finance and quiet-month templates at most 50% of events; no template more than 3 times in 24 months |

## Speed

| # | Measure | Band |
| --- | --- | --- |
| S1 | Persisted turn 120 of the product-perf save (25 staff, 3 products, all rivals), local | under 300 ms (131 ms after M7a sub-task 0) |
| S2 | The full balance run (4 strategies × 10 seeds × 120 turns, plus T5's 20 difficulty runs) | under 65 worker-minutes on CI from M13b (M12r measured 50-52 on main and its branch alike: the runners got slower; CI's need plus 25%, product manager 2026-11-03), under 43 from M10d (CI's measured need plus 25%; `make balance` run alone gates it), under 20 for v1 (first measured run, M7a sub-task 2: 17.5 worker-minutes and 4m43s wall clock locally with 4 jobs; companies of 130+ staff cost about 0.5 s a turn) |

## Recorded results

M7a sub-task 4, after Reece's B1–B4 and C1–C3 (2026-10-30), `make balance` (60 runs × 120 turns, 130 s wall clock with 4 jobs, 8.4 worker-minutes); every target passes:

| Target | Measured | Result |
| --- | --- | --- |
| T1 do-nothing fails | 10/10 | pass |
| T2 wins | bootstrap-frugal 6, steady 4, blitzscale 0 | pass |
| T3 succeed | bootstrap-frugal 6/10, steady 10/10, blitzscale 7/10 | pass |
| T4a seed (median month) | steady 4, blitzscale 1 | pass (bands 1–24 and 1–12) |
| T4b Series A | steady 29.5, blitzscale 19.5 | pass |
| T4c Series B | blitzscale 36 on 7/10 | pass |
| T5 bankrupt | steady easy 0%, standard 0%, hard 0%; blitzscale 30%; bootstrap-frugal 40% | pass |
| T6 tenure | leavers' median 25 months; 11% leave a year; 9% of hires leave in their first year | pass |
| T7 rivals | incumbents 12/12; startups alive after 5 years 54% | pass |
| T8 median ARR | bootstrap-frugal $18.4M, steady $44.2M, blitzscale $57.4M | printed |
| E1, E2 (`test_event_balance`) | 1.35 events a month; cash −1.35% of revenue; morale worst +2.90 | pass |
| E3 | solo founder 15.0 distinct, 18% dull, ≤ 2 repeats; bootstrap before launch 8% dull | pass |
| S2 | 8.4 worker-minutes locally | pass |

Keys changed: `resign.base_bp` 50 → 80; `rivals.startup.raise_chance` 0.6 → 0.25, `raise_months` 18 → 12, `found_rate` 0.02 → 0.03. Findings carried forward (M7a brief, Follow-ups): hard difficulty does not threaten a cautious funded strategy; funded companies plateau at about $45–57M ARR (v1 has one market per product line); a 2-person team launches at about month 21.

### M8 (2026-10-31)

The scripts changed: the second product is now staffed (an M7a bug: hires were never moved to the second team), and from stage 3 the scripts appoint executives (formulas.md 18.9, "Scripts"). `rivals.startup.raise_chance` 0.25 → 0.18; T7 counts the 15.4 startups only.

| Target | Measured | Result |
| --- | --- | --- |
| T1 | 10/10 | pass |
| T2 wins | do-nothing 0, bootstrap-frugal 0, steady 10, blitzscale 0 | **fail** (follow-up for M15) |
| T3 succeed | bootstrap-frugal 7/10, steady 10/10, blitzscale 3/10 | pass |
| T4 | seed 4 and 1; Series A 28 and 18.5; Series B 36.5 on 8/10 | pass |
| T5 bankrupt | steady 0/0/0%; blitzscale 20%; bootstrap-frugal 30% | pass |
| T6 | leavers' median 21 months; 12% a year; 11% in the first year | pass |
| T7 | incumbents 17/17; startups alive after 5 years 58% of 91 | pass |
| T8 median ARR | bootstrap-frugal $12.1M, steady $65.9M, blitzscale $64.0M | printed |
| E3, S2 | as before; 13.0 worker-minutes | pass |
| M8 targets 2–6 | 1.512; 1.088; 0.97 and 359×; 1.472 (3 seeds); all entrants on time | pass (see the M8 brief) |

Blitzscale's founder is removed on 5 seeds around months 92–108: with its second product staffed and its seats filled it reaches about $64M ARR, but its board confidence decays under the burn. Reece approved merging M8 with this recorded (2026-10-31).

### M8r (2026-10-31)

Codex review 1 finding 3: a poached executive now leaves their seat (before, they kept it and its effect from the rival's payroll). Appointees were exec level but still on their old pay, so rivals' offers at the exec market rate took them within months. Product manager's fix: an appointment sets a salary, by default the exec market rate (formulas.md 18.3). Measured on the commit before finding 3, after it, and with the salary:

| Target | Before | Finding 3 | With exec pay | Result |
| --- | --- | --- | --- | --- |
| T3 blitzscale succeeds | 3/10 | 1/10 | 2/10 | **fail**, xfail for M15 |
| M8 target 2 (seats, needs 1.15) | 1.512 | 0.880 | 1.097 | **fail**, xfail for M15 |
| An executive at the default salary stays 6 months (10 real stage-3 games) | — | — | 4/10 seeds | **fail**, xfail for M15: at ordinary morale (about 50), any employee reads "might go" against a market-rate offer |

Every other target is unchanged: T1, T3 for bootstrap-frugal (7/10) and steady (10/10), T4 to T8, E3, and S2 (12.0 worker-minutes run alone). T2 stays the recorded M7c miss.

### M10 (2026-11-01)

Consumer confidence now scales consumer and SMB adoption (formulas.md 20.1); the venture climate is unchanged through 2025.

| Target | Measured | Result |
| --- | --- | --- |
| T1 | 10/10 | pass |
| T2 wins | do-nothing 0, bootstrap-frugal 0, steady 10, blitzscale 0 | **fail**, the recorded M7c miss |
| T3 succeed | bootstrap-frugal 7/10, steady 10/10, blitzscale 4/10 | pass (blitzscale's recorded xfail now passes) |
| T4 | seed 4 and 1; Series A 29 and 19; Series B 37 on 8/10 | pass |
| T5 bankrupt | steady 0/0/0%; blitzscale 20%; bootstrap-frugal 30% | pass |
| T6 | leavers' median 21 months; 12% a year; 11% in the first year | pass |
| T7 | incumbents 17/17; startups alive after 5 years 58% of 91 | pass |
| T8 median ARR | bootstrap-frugal $13.6M, steady $68.6M, blitzscale $74.8M | printed |
| S2 | 12.4 worker-minutes run alone; 22.6 under the parallel suite (not a valid measurement) | pass |
| M8 target 3 (support, needs 1.08) | 1.069 (1.088 before M10): confidence lifts SMB adoption in both arms over 2016-2020 | **fail**, xfail for M15 (Reece, 2026-11-01) |
| 20.5 target 2 (debt saves dilution) | +5.2 founder points (median), bankruptcy +0 points | pass |
| 20.5 target 3 (covenants bite sometimes) | 90% of seeds breach (80% with a 2- or 1-month covenant): blitzscale with venture debt goes below zero cash before its next round on 8/10 seeds | **fail**, xfail for M15 (Reece, 2026-11-01) |
| 20.5 target 4 (the future varies) | 41/50 seeds with a downturn in 2026-2039; 2030 climate sd 0.171 | pass |
| 20.5 target 5 (later rounds happen) | blitzscale reaches a Series C on 8/10 seeds | pass |

### M9 (2026-11-01, on the combined M9 and M10 code)

| Guard | Before M9 (main, M10 merged) | After M9 (combined) | Result |
| --- | --- | --- | --- |
| T1 do-nothing fails | 10/10 | 10/10 | pass |
| T2 wins per strategy | steady 10 | steady 8, bootstrap-frugal 2 | recorded xfail (stays) |
| T3 succeeds: bootstrap-frugal / steady / blitzscale | 7 / 10 / 4 of 10 | 8 / 10 / 5 of 10 | pass (blitzscale's xfail passes) |
| T4a-c seed, Series A, Series B | 4 and 1; 29 and 19; 37 on 8/10 | 4 and 1; 28.5 and 18; 36 on 9/10 | pass |
| T5 bankruptcy: steady easy/std/hard; blitzscale; bootstrap-frugal | 0/0/0%; 20%; 30% | 0/0/0%; 10%; 20% | pass |
| T6 tenure; leaving a year; first-year leavers | 21 months; 12%; 11% | 23 months; 11%; 10% | pass |
| T7 incumbents in business | 17/17 | 23/23 | pass |
| **T7 rival startups alive 5 years on (20-60%)** | 58% of 91 | **62% of 94** | **fail** |
| S2 worker-minutes, run alone | 12.4 | 18.8 | pass |
| M8 target 2 (seats) | 1.097 | 1.005 | recorded xfail (stays) |
| M8 target 3 (support) | 1.069 | 1.113 | recorded xfail, now passes |
| M8 target 5 (blitz Fintech) | pass | 1.317 | pass |
| **§20.5 target 2 (debt saves dilution, needs +5)** | +5.2 points | **+4.8 points** (bankruptcy +0) | **fail** |
| §20.5 target 3 | 90% | 90% | recorded xfail (stays) |
| §20.5 target 4; target 5 | 41/50, sd 0.171; 8/10 | 41/50, sd 0.171; 9/10 | pass |
| Ten-year run through the API (v1 acceptance) | pass | pass | pass |
| Funding diagnostics (a), (b), (c) | pass | pass | pass |
| M5 poaching felt, not crushing | pass | pass | pass |
| **M5 living market: share ratios; launches per category (needs 1.0)** | 0.56-1.65; 1.0 | 0.57-1.65; **0.925** | **fail** (ratios pass) |
| **Potential spotting gap (needs 3.0 PA points)** | 3.04 | **2.83** | **fail** |
| Executive at the default salary stays | xfail | xfail | recorded xfail (stays) |
| §19.8 target 2 (expansion, needs 1.4) | - | 7.014 (last-month ARR 3.44x) | pass |
| §19.8 target 3 | - | $119,331 against $304,020, 60.7% less; split x0.95 | pass |
| §19.8 target 4 (0.8-1.2) | - | 0.850 | pass |
| §19.8 target 5 | - | 10/10 seeds | pass |


M9 keys tuned to get here: `geo.pay_level` 0.876 (Reece); `geo.region_entry.unserved` 0.4 → 0.8 and `.span` 0.4 → 0.2 (rivals entered the served home market and squeezed v1 incumbents: Salesforce's SMB share fell to 0.47 of its start); `geo.region_entry.cooldown_turns` 12; and a product that sells only abroad comes home through `enter_region` only, not v1's per-segment `enter_segment`. Four guards that passed on main still miss after tuning M9 keys (bold above); Reece recorded them for M15 and approved the merge.

**Recorded misses for M15** (`xfail(strict=False)`, Reece 2026-11-01; main's value before M9, after M9, cause):

| Guard | Test | Before M9 | After M9 | Cause |
| --- | --- | --- | --- | --- |
| T7 rival startups alive 5 years on (20-60%) | `test_balance_t7_startups` | 58% of 91 | 62% of 94 | most startups are founded abroad, where they face less competition |
| §20.5 target 2, debt saves dilution (+5 points) | `test_2_debt_saves_dilution` (its bankruptcy half, `test_2_debt_bankruptcy_risk`, stays a hard check) | +5.2 | +4.8 | incumbents' sales abroad fund bigger rival teams |
| M5 living market, startup launches per v1 category (1.0) | `test_1_living_market_launches` (share ratios, `test_1_living_market`, stay a hard check) | 1.0 | 0.925 | most startups are founded abroad, so fewer launch into the v1 home markets |
| Potential spotting gap (3.0 PA points) | `test_judgment_spots_potential` | 3.04 | 2.83 | the city talent bonus raises candidates' CA and so their PA (hires' mean 141 against 133) |

**Top priority for the next balance pass:** expansion is too strong (7.0x vs 1.4x target; home-only blitzscale fails every seed).

### M10b (2026-11-02)

The nightly guards run alone after M10b's feel fixes (event modifiers, crises, numbers in events, self-serve abroad and marketing by region). No balance key outside `events.*` was tuned.

| Guard | Before M10b | After M10b | Result |
| --- | --- | --- | --- |
| T1 do-nothing fails | 10/10 | 10/10 | pass |
| T2 wins per strategy | steady 8, bootstrap-frugal 2 | steady 7, bootstrap-frugal 3 | recorded xfail (stays) |
| T3 succeeds: bootstrap-frugal / steady / blitzscale | 8 / 10 / 5 | 8 / 10 / 5 | pass |
| T4a-c | 4 and 1; 28.5 and 18; 36 on 9/10 | 4 and 1; 27.5 and 18; 36 on 10/10 | pass |
| **T5 blitzscale (standard) bankrupt by the end (10-40%)** | 10% | **0%** | **moved: reported for M10d** (`xfail(strict=False)`, awaiting the product manager) |
| T5 others | 0/0/0%; 20% | 0/0/0%; 20% | pass |
| T6 | 23 months; 11%; 10% | 23 months; 11%; 10% | pass |
| T7 incumbents; startups alive | 23/23; 62% of 94 | 23/23; 62% of 94 | pass; recorded xfail (stays) |
| S2 worker-minutes, run alone | 16.9 | 17.8 | pass |
| §20.5 target 2 (debt saves dilution) | +4.8 (xfail) | passes | recorded xfail, now passes |
| M8 support; T3 blitzscale | xpass | xpass | recorded xfails, still pass |
| Other recorded xfails (M8 seats, covenants, executive retention, M5 launches, potential) | xfail | xfail | unchanged |
| E1, E2 event balance | 1.35 a month; cash −1.35%; morale worst +2.90 | 1.37 a month; cash −1.68% (worst −2.69%); morale worst +1.38 | pass |
| §23.7 target 1: critical events per 18 months with 20+ staff (steady, 10 seeds) | - | 1.08; shortest gap 6 months | pass |
| §23.7 target 2: every template choice has an effect or says do nothing; 28 benefit templates carry a modifier | - | data tests | pass |
| Ten-year run through the API | pass | pass | pass |

### M10c (2026-11-02)

The §24.5 targets (formulas.md §24.5), printed by `tools/m10c_targets.py` and checked nightly by `tests/balance/test_m10c_balance.py`. From each seed's steady game at its first month of stage 3 (M8's fork), five senior seat holders (CTO, CRO, CMO, COO, CFO) are added and appointed, then 36 months in three arms: `steady` (score 15, no authority, the steady script), `delegated` (score 15, every seat given authority at its defaults; the founder only approves proposals and refills a seat that falls vacant, as the steady script does) and `delegated_8` (the same at score 8). 10 seeds, all reach stage 3 (turns 78-89).

| Target | Value | Result |
| --- | --- | --- |
| 1. Delegated within 15% of steady (median ARR) | 0.92; no live product below its maintenance line in any month | pass |
| 2. Score 15 against score 8 (median ARR) | 1.29 | pass |
| 3. No runaway hiring: caps; support coverage within 0.1 of the target | 0 runs over a builder or seller cap; mean monthly shortfall at most 0.009 (worst single month 0.27, seed 8: two support people left in one month and the COO's plan filled in two) | pass |
| 4. Founder energy unspent on average | 94% | pass |

One balance default was set: the CRO's default seller cap `exec_authority.defaults.cro.headcount_cap` is 20 (10 held delegated ARR at 0.83 of steady; every delegated run sat at the cap). No other balance key changed; golden snapshots are unchanged (no script gives authority).

### M10d balance checkpoint (2026-11-02)

One pass over v1 and M8-M10c (product manager's decisions of 2026-11-02 in the M10d brief). Every target, before (`m10c-done`) and after; 10 seeds unless stated. **No xfail remains in the suite.**

| Target | Before | After | Result |
| --- | --- | --- | --- |
| T1 do-nothing fails | 10/10 | 10/10 | pass |
| T2 wins per strategy (each <= 6) | steady 7, frugal 3 | steady 6, frugal 4 | pass (xfail removed) |
| T3 succeeds: frugal / steady / blitzscale | 8 / 10 / 5 | 8 / 10 / 10 | pass (xfail removed) |
| T4a-c | 4 and 1; 27.5 and 18; 36 on 10/10 | 4 and 1; 27.5 and 18; 36 on 10/10 | pass |
| T5 steady easy / standard / hard; frugal | 0 / 0 / 0%; 20% | 0 / 0 / 0%; 20% | pass |
| **T5 blitzscale (standard) bankrupt** | 0% (band 10-40%) | 0% (**band 0-40%**) | **re-banded** (product manager, 2026-11-02): with Series C and D raised as soon as allowed, blitzscale's failure mode is board removal or slow growth, not bankruptcy; it ends every seed with $1.5-2.9B of cash (see the M15 follow-up on late-round sizing) |
| T6 tenure; leaving a year; first-year leavers | 23; 11%; 10% | 22; 12%; 11% | pass |
| T7 incumbents | 23/23 | 23/23 | pass |
| **T7 startups alive 5 years** | 62% of 94 (band 20-60%) | 61% of 98 (**band 20-65%**) | **re-banded** (product manager, 2026-11-02): most startups are founded abroad, where markets are less served (M9) |
| E3 template variety | pass | pass | pass |
| **S2 balance run, worker-minutes on CI** | 28.2 (< 20) | 18.0-34.2 across four CI runs (**< 43**) | pass; **S2 for v2** is CI's need (34.2, its highest reading) plus 25%. `make balance` gates it alone (CI's nightly "balance" job); inside the parallel nightly it is printed only |
| Median employee morale, steady / blitzscale | 56.5 / 53.7 | 62.3 / 60.2 | pass (58-68) |
| Executive retention (score-14 CTO, 6 months) | 7/10 (xfail) | 8/10 | pass (>= 8; xfail removed) |
| 15.7 target 4, poaching approaches a year; accepted | 1-4; in 20-60% | 4.00; 14% | pass (**acceptance band 10-40%**, re-banded by the product manager: happier staff refuse more offers) |
| 15.7 target 6 (new), staff lost to rivals a year, 30+ staff: steady / blitzscale | 0.14 / 0.36 | 0.58 / 1.05 | pass (0.5-1.5) |
| M5 launches per v1 category | 0.925 (xfail) | 1.02 | pass (xfail removed) |
| Potential spotting gap (PA points) | 2.83 (xfail) | 2.83 | pass at the approved **re-band >= 2.8** (the city talent bonus raises candidates' CA and so their PA, M9) |
| 18.9 seats | 1.097 (xfail) | 1.370 | pass (xfail removed) |
| 18.9 support; blitz | 1.069 (xfail); pass | 1.101; 1.263 | pass (xfail removed) |
| E1, E2 event balance | 1.37 a month; cash −1.68%; morale worst +1.38 | 1.37 a month; cash −1.36% (worst −2.62%); morale worst +1.54 | pass |
| 19.8 target 2 expansion | 6.93x (home alive 5/10) | 2.18x (all alive) | pass (1.4-2.5x) |
| 20.5 target 2 debt saves dilution | +4.8 (xfail) | +6.9 | pass (xfail removed) |
| 20.5 target 3 covenants breach | 90% (xfail) | 60% | pass (20-60%; xfail removed) |
| 20.5 targets 4, 5 | pass | 41/50, sd 0.171; 10/10 reach a C | pass |
| 23.7 target 1 critical events per 18 months, 20+ staff | 1.08 | 1.19 | pass |
| 24.5 targets 1-4 | 0.92; 1.29; 0 over caps, 0.009; 94% | 0.94; 1.33; 0 over caps, 0.012; 94% | pass |
| Founder energy, hands-on (brief sub-task 5) | - | removed | **a manual check** in Reece's next playtest (product manager, 2026-11-02); the delegated target is 24.5 target 4 |

Strategy change (product manager, 2026-11-02): blitzscale raises every round as soon as allowed, now including Series C ($80M) and D ($200M), largest amount offered.

Keys and data tuned: `morale.target_base` 50 to 56; `resign.morale_floor` 40 to 50; `finance.multiple_base` 4 to 2.5 and `multiple_per_growth` 4 to 5.5; `rivals.need.poach_gain` 0.007 (unchanged after trials); `rivals.poach.leave_penalty` -0.5 to -0.3 and the new `seat_holder_weight` 0.4; `geo.region_entry.unserved` 0.8 to 0.6 and `cooldown_turns` 12 to 6; `markets.localize_cents` $40,000 to $80,000 and `localize_months` 3 to 6; Europe and East Asia sizes 0.80 and 0.70 to 0.55 and 0.45 (`categories.yaml`); `debt.venture.max_of_round_bp` 3000 to 5000; `events.crisis.breach_chance` 0.004 to 0.008, `outage_chance` 0.003 to 0.006, `key_exit_top_fraction` 0.10 to 0.20. One formula change, approved: a rival's poach target is drawn by CA (§15.6).

### M11 R&D tree and era milestones (2026-11-02, lane A)

`make balance` on the merged-first M11 code against main at `m10d-done` (M10d table above); 10 seeds. The full nightly suite (27 tests: every v1, M8, M9, M10, M10b-d target and M11's) passes; **no xfail added**.

| Target | Before (m10d-done) | After (M11) | Result |
| --- | --- | --- | --- |
| T1 do-nothing fails | 10/10 | 10/10 | pass |
| T2 wins per strategy (each <= 6) | steady 6, frugal 4 | steady 6, frugal 4 | pass (at 21.6's `era_bonus` 0.3 it was steady 7: tuned to 0.15) |
| T3 succeeds: frugal / steady / blitzscale | 8 / 10 / 10 | 8 / 10 / 10 | pass |
| T4a-c | 4 and 1; 27.5 and 18; 36 on 10/10 | 4 and 1; 27.5 and 18; 36 on 10/10 | pass |
| T5 steady easy / standard / hard; blitzscale; frugal | 0 / 0 / 0%; 0%; 20% | 0 / 0 / 0%; 0%; 20% | pass |
| T6 tenure; leaving a year; first-year leavers | 22; 12%; 11% | 21; 12%; 11% | pass |
| T7 incumbents; startups alive 5 years | 23/23; 61% | 23/23; 60% of 99 | pass |
| T8 median ARR: frugal / steady / blitzscale | printed | $23.8M / $75.4M / $90.9M | printed |
| E3, S2 | pass | pass; 15.3 worker-minutes locally | pass |
| 21.8 target 1: AI demand January 2024; others January 2020 | 359x | 350x; 0.944-1.000 of before | pass |
| 21.8 target 2: research / steady median ARR net; quality | - | 1.11 (gross 1.13); +18.7 | pass |
| 21.8 target 3: AI lab before 2017; rivals early in do-nothing | - | 10/10; 0% | pass |
| 21.8 target 4: a lead of 30 after 46 months | - | 14.95 | pass |
| 21.8 target 5: licence / research for 15 points | - | 0.67 | pass |

Tuned (`rnd.*` only; the M11 brief's Decisions): `rival.era_bonus` 0.15, `rival.need_span` 30, `rate` 0.4, `cap_per_point` 0.010, `feature_per_point` 0.005, `license.price_per_point_cents` $24,000. Golden snapshots unchanged.

### M12a Cloud, data centres and supply shocks (2026-11-03, lane B, merged after M11)

The full nightly suite on the combined M11 + M12a code (golden snapshots regenerated once). M12a adds four cloud incumbents and two entrants, and amends ADR-0013 so rivals' streams are keyed by stable identity (appending a company reseeds no one outside its category); that change reseeds every game once against main. Every guard passes except three, measured on 10 seeds and, to separate seed luck from an M12a effect, on seeds 11–40 on both the combined code and main (with M11). T2's cap scales to 18/30 on 30 seeds.

| Guard | Band before | Combined, seeds 1–10 | Combined, seeds 11–40 | main, seeds 1–10 | main, seeds 11–40 | Ruling (product manager, 2026-11-02) |
| --- | --- | --- | --- | --- | --- | --- |
| T2 wins per strategy | each ≤ 6/10 (18/30) | steady 8, frugal 2 | steady 22, frugal 8 | steady 6, frugal 4 | steady 21, frugal 9 | xfail(strict=False): "steady wins 21–22/30 on main and combined; M15's v2 strategies should split wins" (the one permitted exception to no new xfails) |
| T5 bootstrap-frugal (standard) bankrupt | 20–50% | 10% | 7% | 20% | 7% | re-banded to 0–50%; M15 decides whether bootstrapping should carry more risk |
| M5 living market: seeds with a share breach | 0 | 1 | 0/30 | 0 | 0/30 | seed variance: at most 1 of 10 |

Launches per v1 category (M5 living market, ≥ 1.0): combined 1.0 (1–10) and 1.17 (11–40); main 1.08 and 1.12.

M12a's own §22.7 targets (`tools/m12a_targets.py`, nightly): T2 0.62 at 80% use and 1.23 at 40% (general data centre built January 2016); T3 10/10; T4 server +30%, GPU +60%, AI margin gap +15.7 points at 0.45× reference price (+7.0 at reference) with the GPU table tuned to $20,000 capex and $200 power, a GPU data centre at 40% use costing at least 1.22× spot in every build month; T5 8/10; T6 1.05 and 0.17 outages a year.


### M13 IPO, public company, and Chair and CEO (2026-11-03, lane B, merges before M12b)

The full nightly suite on the M13 branch (main at `m12a-done` plus M13): 29 passed and 1 xfailed, the existing T2 xfail (product manager, M12a); **no xfail added**. `make balance` (10 seeds, 120 turns) gives the same table on `main` and on M13. Steady and blitzscale now hire banks when eligible, but no 120-turn guard moved: blitzscale's earliest listings fall in months 108–121.

| Target | main | M13 | Result |
| --- | --- | --- | --- |
| T1 do-nothing fails | 10/10 | 10/10 | pass |
| T2 wins per strategy (each ≤ 6) | steady 8, frugal 2 | steady 8, frugal 2 | xfail as before (M12a ruling) |
| T3 succeeds: frugal / steady / blitzscale | 9 / 10 / 9 | 9 / 10 / 9 | pass |
| T4a-c | 4 and 1; 27.5 and 17.5; 36 on 9/10 | same | pass |
| T5 steady easy / standard / hard; blitzscale; frugal | 0 / 0 / 0%; 10%; 10% | same | pass |
| T6 tenure; leaving a year; first-year leavers | 22; 12%; 11% | same | pass |
| T7 incumbents; startups alive 5 years | 27/27; 55% of 98 | same | pass |
| T8 median ARR: frugal / steady / blitzscale | $22.0M / $74.6M / $92.2M | same | printed |
| E3, S2 | pass; 26.4 worker-minutes | pass; 26.7 | pass |

M13's own §25.9 targets (`tools/m13_targets.py`, nightly), 10 seeds:

| Target | Value | Band | Result |
| --- | --- | --- | --- |
| T2 IPOs by turn 180: steady / blitzscale | 6/10 (2020–2021) / 5/10 (2019–2020) | ≥ 4 each | pass |
| T2 median first-day return | +6.6% | 0–30% | pass |
| T3 guiding 10% above trend: quarters missed | 100% | ≥ 60% | pass |
| T3 median price after 3 years, above / at trend | 0.51 | ≤ 0.85 | pass |
| T4 reference listing P/S (growth 70%, margin −21%; M43: the IPO floor from real listings, $20.5M game ARR): 2012–2019 / 2020–2021 | 17.1× / 25.6× (2022 fall 37%) | 15–30 / 25–45, fall ≥ 25% (re-banded by Reece, 2026-11-19; was 4–15 / 8–25, ≥ 30%) | pass |
| T4 Jan → Dec 2022 | 10.4× → 5.0× (−52%) | ≥ 30% fall | pass |
| T5 CEO (score 14, full authority) / steady script, median ARR over 36 months | 1.01 | 0.85–1.15 | pass |
| T5 the Chair's energy spent | 0% | ≤ 40% | pass |

Actual listings' P/S: steady 14.7–22.1× (2020–2021), blitzscale 5.5–7.2× (2019–2020, loss-making). Tuned (`public.*` and `ipo.*` only): `public.multiple` growth 25 → 18 and margin 15 → 5; `ipo.min_growth` 0.40 → 0.20. Golden snapshots unchanged.

### M12b Hardware, devices and fabless chips (2026-11-03, lane A, merged after M13)

The full nightly suite on the combined M13 + M12b code (`main` at `m13-done` plus M12b; CI nightly run 41689697846): every test shard passes; `make balance` fails only on T2, the existing xfail (product manager, M12a). **No xfail added**, no guard tuned and no M13 key touched. Golden snapshots unchanged. No guard other than the ruled T2 misses on seeds 1–10, so no 11–40 measurement was needed.

| Target | main (M13's record) | M13 + M12b | Result |
| --- | --- | --- | --- |
| T1 do-nothing fails | 10/10 | 10/10 | pass |
| T2 wins per strategy (each ≤ 6) | steady 8, frugal 2 | steady 8, frugal 2 | xfail as before (M12a ruling) |
| T3 succeeds: frugal / steady / blitzscale | 9 / 10 / 9 | 9 / 10 / 9 | pass |
| T4a-c | 4 and 1; 27.5 and 17.5; 36 on 9/10 | same | pass |
| T5 steady easy / standard / hard; blitzscale; frugal | 0 / 0 / 0%; 10%; 10% | same | pass |
| T6 tenure; leaving a year; first-year leavers | 22; 12%; 11% | same | pass |
| T7 incumbents; startups alive 5 years | 27/27; 55% of 98 | 39/39 (twelve hardware and chip incumbents added); 55% of 98 | pass |
| T8 median ARR: frugal / steady / blitzscale | $22.0M / $74.6M / $92.2M | same | printed |
| E3, S2 | pass; 26.4 worker-minutes | pass; 37.1 | pass (S2 < 43 on CI; the twelve rivals cost about 40% more run time) |

M12b's own §26.6 targets (`tools/m12b_targets.py`, nightly `tests/balance/test_m12b_balance.py`), 10 seeds, combined code:

| Target | Value | Band | Result |
| --- | --- | --- | --- |
| T2 15-person devices company on contract, gross margin in year 3 (price 0.8 x reference) | 32.6% on 10/10 | 30–45% on ≥ 6/10 | pass |
| T3 plant (20,000 a month, Jan 2013, yield 0.92): cost per good unit / $13 fee | 0.69 at 75%, 0.66 at 80%; 1.35 at 30% | ≤ 0.70 at ≥ 75%; ≥ 1.30 at 30% | pass |
| T4a own mobile SoC: device margin points after 3 years | +8.5 on 10/10 | ≥ +8 | pass |
| T4b own AI accelerators: GPU capex per CU | −49% | ≥ 20% cut | pass |
| T5 no contract before the 2021 shortage: fewer units in 2021–2022 | 30% on 10/10 | 15–35% | pass |
| T6 NVIDIA share of hyperscaler AI-accelerator units in 2023 (do-nothing) | 100% on 10/10 | ≥ 50% on ≥ 7/10 | pass |

Notes: T2–T5 are scripted (demand above capacity; price, cost and allocation fix the outcome), so they barely vary by seed. T6's 100% is because AMD goes bankrupt around 2020 (feature pushes grow its builder pools in the fast hardware markets) and Cerebras and Groq sell almost nothing; listed as an M15 follow-up. Tuned (M12b's own data only): rivals' hardware cost of goods 40–45% of reference, the mobile SoC wafer $2,000, cost leaders' and AMD's cash cushion 60 months.

## M13b: executive ambition and visible eras (§27.5)

`tools/m13b_targets.py`, nightly `tests/balance/test_m13b_balance.py`, 10 seeds, measured 2026-11-05 on `m13b-ambition` after the product manager's two rulings of 2026-11-04 and the new-product calibration of 2026-11-05.

How the arms run:
- **Targets 1-4 and 7** fork each seed's steady game at stage 3 and appoint six senior seat holders.
- **Targets 1-4** give every seat authority, then play 36 months as on Holiday (auto-approve at the default 5% of cash).
- **Target 7's founder arm** (`steady_regions`) plays M10c's steady script with the same holders and no authority. It also launches its live product in the CRO's best region whenever the CRO's gates are met, at most once per 24 months.
- **Target 5** runs M11's 10-person AI lab from January 2014 with an AI product. The era arrives in month 52 or 53, and the run compares the window against no window in that same month.

| Target | Value | Band | Result |
| --- | --- | --- | --- |
| 1 new product and new region launched | 8/10 seeds | ≥ 7/10 | pass |
| 2 median ARR at 36 months, pitches / pitches off | 1.68 | ≥ 1.10 | pass |
| 3 hit rate (central case), score 15 against score 8 | 86% against 40% (+46 points) | ≥ +10 points | pass |
| 4 pitches a year per company, median | 2.3 | ≤ 8 | pass |
| 5 AI customers at the window's end, window / no window | +38%, +39%, +43%, +36%, +80%, +32%, +30%, +56% (7 of 8 seeds in band) | +25–60% on ≥ 7 | pass |
| 5 information: early era / on schedule | +303%, +319%, +303%, +299%, +392%, +237%, +237%, +258% | none | information |
| 7 median ARR at 36 months, pitches / founder's steady + regions | 1.10 ($127M against $116M; the founder launched 2 regions on every seed) | ≤ 1.2 | pass |
| S2 | re-banded to < 65 worker-minutes on CI (product manager, 2026-11-03) | | band only |

Tuned keys:
- target 3: `pitch.region_capture` 1.7, `pitch.team_builders` 6, `pitch.team_ready_months` 3, `pitch.new_product_share` 0.04;
- target 5: `rnd.first_mover_cap` 5, `first_mover_brand` 6, `first_mover_appeal` 1;
- target 7: `pitch.base` 0.15, `per_ambition` 0.01, `chance_clamp` [0.05, 0.9].

Hit rates by kind, score 15 against score 8:

| Kind | Score 15 | Score 8 |
| --- | --- | --- |
| region | 10/12 | 0/12 |
| office | 4/4 | 4/5 |
| research | 2/2 | 2/2 |
| campaign | 1/1 | 4/4 |
| new product | 0/2 | 0/2 |

The per-kind table above was measured before the share calibration.

New-product calibration (2026-11-05). One pass at the pre-tuning pitch rate, for sample size: CPOs at scores 15, 12 and 8 on seeds 1-10.
- At share 0.25: 1/8, 0/7 and 0/6 hits, with the score-12 median of measured / central at 0.15.
- At **0.04** (shipped): 4/8 (50%), 2/7 and 2/6 (33%), with the score-12 median at 0.92.
- Score 8 is one hit over its ≤ 30% aim; that's an M15 follow-up.

Target 7 sweep (`pitch.base` / `per_ambition`): 0.45/0.04 ×1.54; 0.35/0.03 ×1.33; 0.25/0.02 ×1.26; 0.2/0.015 (floor 0.1) ×1.28; 0.15/0.01 (floor 0.05) ×1.10. Target 1 held at 8-9/10 throughout.

### M14b People and press (2026-11-05, lane B, merges before M14)

The full nightly suite on `m14b-press` (main at `44b9fe3` plus M14b): 30 passed, 1 xfailed (T2, the recorded known miss), 2 failed. One failure, the ten-year API run, came from a Replace 500 since fixed in `777f425`; it passes on its own. The other guard fails against `main`, and no M14b key fixes it:

| Guard | Band | main, seeds 1–10 | M14b, seeds 1–10 | main, seeds 11–40 | M14b, seeds 11–40 | M14b keys tried |
| --- | --- | --- | --- | --- | --- | --- |
| M10 20.5 target 3: blitz_debt seeds that breach a covenant | 20–60% | 60% (6/10) | 70% (7/10; seed 6 flips) | 70% (21/30) | 70% (21/30) | `press.max_per_quarter` 1: 7/10; `press.measured_brand` 0, `feud.target_mult` 1.0, `press.cred_hiring` 0: 7/10 each; only with press moments off (`max_per_quarter` 0) does it return to 6/10 |

Reading: over 30 seeds `main` and M14b agree (70%), above the band on both. On the standard seeds `main` sits at the band's top and M14b's press events (they join the event flow and move later draws) flip seed 6. **Ruling (product manager, 2026-11-04):** a pre-existing miss, not M14b's. It is a known miss (`M10.T3` in `backend/tst/balance/known_misses.py`, owner M15) that fails only at 90% or more of seeds, M10's original measured value; `test_3_covenants_bite_sometimes` xfails while the rate is above 60% and under 90%. See Known misses above.

M14b's own §29.7 targets (`tools/m14b_targets.py`, nightly), 10 seeds, all pass: T2 three kept promises +10.7 brand at 24 months (+5 to +15), three broken −11.1 (−10 to −25) with sentiment 10% lower (5–15%); T3 1.2 press moments a year (≤ 6); T4 rivalry on 7/10 bold steady runs (5–9), that rival's moves against the player +26% (20–60%); T5 Replace fills 50% sooner (30–50%). Tuned (`press.*` and `feud.*` only): `feud.bold_mention` 10 → 20, `feud.decay` 2 → 1, `press.statement_chance` 0.6, `press.jab_base` 0.3; releases count as speaking moves.

## M14: mergers and acquisitions (§28.9)

`tools/m14_targets.py`, nightly `tests/balance/test_m14_balance.py`, 10 seeds, measured 2026-11-05 on `m14-mna` after the product manager's ruling on target 4.
- **Scripted deals (targets 2-4):** each seed's steady game at month 36, funded for the deals, bids for up to three private companies (the displayed midpoint, then the counter; two integrated, which must have at most `integration.max_staff` staff; one kept as a brand) and one listed company (stepping the premium by 5 points until its board agrees, integrated if within the limit), then plays 12 months.
- **Target 5:** "steady + regions" against "acquirer" (plus one startup a year when cash covers 18 months), 120 months.
- **Target 6:** a deal at 40% combined share in January 2021, reviewed on each seed.
- **Target 7:** do-nothing games, 120 months.

| Target | Value | Band | Result |
| --- | --- | --- | --- |
| 1 nothing moves without deals | golden snapshots unchanged; earlier targets as before (re-run on the combined code at the lane merge) | as before | pass |
| 2 private deals, price / V_f (median) | 1.37 | 1.0-1.6 | pass |
| 2 listed friendly deals, premium (median) | 35% | 25-50% | pass |
| 3 key people lost within 12 months, integrated (median) | 25% | 10-30% | pass |
| 3 the same, kept brands | 0% | <= 10% | pass |
| 4 payroll cut by integration, every integrated deal (median) | 24% (scripted 23%, the acquirer's startups 52%) | 15-35% | pass |
| 5 acquirer / steady + regions, median ARR at year 10 | 1.05 | 1.0-1.4 | pass |
| 6 deals at 40% blocked after review, after 2020 | 4 of 10 seeds (40%) | 15-50% | pass |
| 7 incumbents' startup purchases a decade (median) | 2 | 1-4 | pass |

**Tuned keys:**
- `integration.flight_brand` 0.03 -> 0.007;
- `integration.flight_base` 0.02 -> 0.01;
- `mna.rival_rate` 0.04 -> 0.008, then 0.005 at the lane merge: M12a's living-market guard read 0.97 launches per category (39 of 40) at 0.008 and passes at 0.005 (1.00, as `main`). The guard is on its floor on `main`, so it is not monotonic in the rate (0.004 and 0.006 read 0.97). The table above is measured at 0.005.

**Target 4 (2026-11-05 ruling).**
- **The rule:** each acquired product keeps its revenue share of the target's staff, less a synergy by function (sellers and marketers 0.40 where the acquirer already sells in the category, else 0.15; builders 0.10; other key people 0.30).
- **The limit:** only targets with at most 250 staff integrate.
- **Tuning:** none needed; the synergy keys land it in band as given.
- **Startups:** their figure mostly reflects departures, since they have few or no pool staff.
- **Before the ruling:** the maintenance-line rule cut 87% (scripted) and 51% (startups).

### v2 final (M15a, 2026-11-08): the combined code with M15b, final keys

Nine strategies × 10 seeds × 120 months (V1–V4), 30 seeds (V1), steady_regions and research_heavy × 10 seeds to December 2039 (V5), a 2039 stage-4 save (V6).

| Target | Value | Band |
| --- | --- | --- |
| V1 most wins of one founder-played strategy | research_heavy 4, acquirer 3, steady_regions 2, integrator 1 | ≤ 5 of 10 |
| V1 strategies with a win over 30 seeds | 4 (research_heavy 16, steady_regions 6, acquirer 6, integrator 2) | ≥ 4 |
| V2 research_heavy / steady_regions median ARR; wins | 1.17×; 4 of 10 | 1.0–1.4×; ≤ 4 |
| V3 integrator − steady_regions operating margin; ARR | −0.2 pts (66.7% vs 66.8%); 1.03× | ≥ −1 pt (re-banded); 0.85–1.25× |
| V3.ai integrator_ai − ai_regions margin | +0.9 pts | +3 to +10: known miss (M23) |
| V4 ceo / steady_regions median ARR | 1.39× | ≤ 1.4× (re-banded) |
| V5 era arrivals 2026–2039 (median) | 7, 7 | ≥ 5 |
| V5 total demand growth in the 2030s | 48.4%, 48.2% a year | ≥ 4% |
| V5 2026 rivals alive in 2039 | 64%, 65% | ≥ 30% |
| V5 cells with a rival launch | 77%, 68% | ≥ 75%: research_heavy a known miss (M23) |
| V5 steady_regions at stage 4 by 2039 | 10/10 | ≥ 5 |
| V6 2039 stage-4 turn time (113 staff) | 454 ms median (blocks 492, 454, 451) | ≤ 1.0 s |
| V7 covenant breaches while cash is positive | 60% (seeds 1–10 and 11–40) | 20–60% |

Earlier milestones on the final keys: v1's runner (`make balance`, CI) passes every gate; T7 39/39 incumbents and 49% of startups alive at five years; M5's living market 1 breach, launches per category above 1; M8 §18.9 seats, support and blitz (bound 1.2 → 1.14: rival fintech startups now launch with features, main 1.224, M15a 1.145); M10 §20.5 targets 2–5; M11 §21.8 targets 2, 3 and 5 (target 2 1.14 net); M13 §25.9 targets 2–5; M13b §27.5 targets 1–7; M14 §28.9 and M14b §29.7 (CI nightly, final head). S2 re-set 65 → 140 worker-minutes (nine strategies; CI measured 112.2).

Tuned in M15a (before → after): `rnd.rate` 0.4 → 0.3 (V2); `debt.venture.covenant_burn_months` 3 → 2 (V7); `rivals.startup.start_feature_share` new, 0.3 (V5); `rivals.startup.small_staff` 3 and `small_months` 24 new (V5); `rank.brand` stays 0 (0.5 moved V1–V4 out of band even with the tie-break fixed; an M23 follow-up).

## M24: the founder's life (§32.7)

### M24 The founder's life (2026-11-07, lane C, merges before M16)

`tools/m24_targets.py` (nightly `tests/balance/test_m24_balance.py`), 10 seeds:

| Target | Band | Value |
| --- | --- | --- |
| T1 nothing moves for a founder who never strains | no burnout at use <= 0.6 (property test); guards pass | the scripted strategies spend more than 0.6 of a month's energy in 4.5% of months and never burn out (0 in 20 ten-year runs); golden snapshots unchanged |
| T2 all energy every month | first burnout in months 3–6 | month 5 on every seed (`stress.load` 30) |
| T2 Holiday twice a year, use <= 0.8 | at most 1 burnout in 10 years | none |
| T3 blitzscale's top trait at year 10, leading the next by 5 or more | Reckless or Ruthless on >= 6 | 6 of 10 on the code merged with M15a (Reckless; seeds 2, 4, 8 and 9 have no clear top; 8 of 10 before M15a merged). First build: 0 of 10 |
| T3 steady's top trait at year 10, leading the next by 5 or more | Beloved or Visionary on >= 6 | 8 of 10 (Visionary 25; seeds 3 and 10 have no clear top) |
| T4 antitrust blocks at $500k a month for 5 years | fall 20–40% | 38% (influence 73–100 at year 5) |
| T4 a scandal in 10 years | on 3–7 seeds | 5 of 10 |
| T5 $10M a year of grants | hiring appeal <= 0.03; Beloved +5 to +10 | +0.030; +6.0 |

T3 follows the product manager's ruling of 2026-11-07: three new Reckless sources (runway under 6 months while burning, a down round, headcount doubled in a year) and the 5-point lead in the measure. Tuned (M24's keys only): `persona.sources.down_round` 8 → 70 (blitzscale's down rounds close in months 87–99, and the drift leaves `20 + S − 2 × (119 − t)` at year 10; 6 seeds need S ≥ 59); `foundation.beloved_k` 2 → 3 (at 2, $10M a year raised Beloved by 4); `influence.risk_rate` 0.002 → 0.0005 (at 0.002 a scandal broke on 8 of 10 seeds; 0.0015 and 0.001: 8; 0.0008: 7; 0.0006: 6; 0.0005: 5).

`stress.load` 40 → 30 (product manager, 2026-11-08): at 40, M15a's research_heavy burned out (stress 82 around month 61) and its 10-year guard failed (research_heavy 5 of 10 wins); at 30 it is back to `main`'s known miss. Values above are on the code merged with M15a, at `stress.load` 30.


## M16: the holding company and subsidiaries (§31.9)

### M16 Holding company (2026-11-08, v3)

`tools/m16_targets.py` (`tst/balance/m16.py`), 10 seeds: M13's listed company keeping two small revenue-earning rivals as brands at their public value (U unrelated, I supplying its compute at cost).

| Target | Band | Value |
| --- | --- | --- |
| T1 nothing moves for a single company | goldens unchanged by sub-tasks 1–2 | golden snapshots unchanged through sub-task 7 (no group in the golden runs); consolidation tests below |
| T2 consolidation is right | property tests; 31.8's examples; a three-level group by hand | `tests/property/test_m16_consolidation.py` (cash, NCI, every turn balances, three levels), `tests/unit/test_m16_formulas.py`, `test_m16_stakes.py::test_31_8_nci_through_consolidation`, `test_m16_group_membership.py::test_a_nested_group_consolidates_each_company_once_and_balances` |
| T3 spin off the unrelated subsidiary | founder's value up on 40–80% | **8 of 10** (met) |
| T3 spin off the integrated one | lowers it on most | **3 of 10 (missed)** |
| T4 grow vs return cash, revenue after 3 years | +20% to +60% | +83%, +67%, +60%, +72%, +47%, +40%, +39%, +39%, +33%, +46%: **7 of 10 in band** (seeds 1, 2, 4 above) |
| T4 cash returned, return cash / grow | 2–4x | 1.9x, 2.2x, 2.1x, 2.1x, 2.3x, 2.3x, 2.3x, 2.3x, 2.4x, 2.3x: **9 of 10 in band** (seed 1 at 1.9x) |
| T5 a complaint within 6 months | every seed | **10 of 10** (month 6 on every seed) |

Tuned (`group.*` only): `group.mandate.grow_payout` 0.5 and `grow_keep_months` 6 set the cash ratio (1.0 gave 1.2x, 0.4 gave 2.5–3.1x with the larger brands of a first fixture); `supply_cost`, `discount.synergy` and `discount.per_segment` were tried at 0.3 / 0.5 / 0.02 without moving T3's integrated half (1 of 10) and are left at 0.80 and §31.7's 0.15 and 0.03. A marketing multiplier per mandate had no effect (the brands' products carry no marketing budget) and was removed.

**Reece's ruling (2026-11-08): merge with these misses recorded** as known misses for a later ruling. T3's integrated half and T4's revenue band are open (see the brief's follow-ups): the lost in-group saving is small next to what a spin-off gains, and T4's revenue gap comes from the grow/harvest brand styles the directive mapping fixes.

## M17: commodities, offtake and regional power (§33.6)

### M17 Commodities and power (2026-11-08, v3 lane A, merges before M18)

`tools/m17_targets.py` (`tst/balance/m17.py`), nightly `tests/balance/test_m17_balance.py`, seeds 1–10.

| Target | Band | Value |
| --- | --- | --- |
| 1 history holds | every month equal to the file; nothing ahead in the API | 0 months off on 10 seeds; `tests/integration/test_api_commodities.py` (planted future rows never shown) |
| 2 reference phone at the lithium peak against 2020 | +3–8% | +7.3% (Nov 2022: $249.15 against $232.11) |
| 3 lithium and cobalt offtakes from 2020, 2022 gross margin vs spot | ≥ +3 points | +3.1 to +3.3 on 10/10; no breaches |
| 4 cheapest region's data-centre opex per CU | ≤ 0.85 × North America | 0.85 (South and Southeast Asia); §22.7 target 4 for North America +15.6 points (unchanged) |
| 5 a shock in 2026–2039, per good; index above 3.0 | 6–10 of 10; ≤ 36 months | 7–10 of 10; 24 months (seeds 11–40: 22–29 of 30, 25 months) |
| 6 software-only | golden snapshots unchanged | unchanged |

Tuned (M17's keys only): `commodity.mixes.device_bom.share` 0.15 → 0.033 (43% at 0.15; at 0.025 target 3 was +2.5), `commodity.phi` 0.9 → 0.6 (103 months above 3.0 at 0.9). M12b's §26.6 on this branch: T2 32.5% on 10/10, T3 0.69 / 0.66 / 1.35, T4a +8.4, T4b −49%, T5 30% on 10/10, T6 100%; M12a's §22.7 all as before.

## M18: prospecting and exploration (§34.6)

### M18 Exploration (2026-11-09, v3 lane B; on the combined code with M17's price deck and suppliers)

`tools/m18_targets.py` (`tst/balance/m18.py`), seeds 1–30. The scripted explorer is a stage-3 company with six geologists (geology and data at the team's skill) that desk-studies twelve (region, commodity) pairs, licenses the four best high-band blocks of each, surveys, samples anomalies, drills 20 holes where the sample's upper grade could pay, scopes, infills to 40 holes, goes to a definitive study when the scoping NPV midpoint is positive, applies for the permit and answers protests with a benefit agreement; seven years of search, played to year 14.

| Target | Band | Value |
| --- | --- | --- |
| T1 estimates converge (skill-10 team, every deposit) | 20 holes ±15%, 40 holes ±8% (median) | ±14.2%, ±7.5% |
| T2 geologists matter (skill 15 vs 8) | 1.5–2.5x feasible projects per dollar; ranges 25–40% narrower | 1.59x per dollar of discovery spend (1.42x per dollar of all spend); 39% narrower. On the M17 stub deck before the merge: 1.72x (1.52x) |
| T3 a gamble (skill-12 team) | $20–60M per feasible, permitted project over 3–8 years; ≥ 40% of surveyed blocks end in nothing | $42M median; 7.0 years licence to permit; 84% end in nothing (1 in 6 surveyed blocks becomes feasible); stub deck: $46M, 7.2 years, 83% |
| T4 geography is real | the leading region on ≥ 7 of 10 seeds | copper Latin America 27/30, lithium Oceania 26/30, cobalt Africa 29/30, rare earths East Asia 29/30 |
| T5 permits vary | North America ≥ 1.5x Latin America (median) | 64 vs 36 months (1.79x) |
| T6 nothing else moves | a company that never explores plays exactly as before | golden snapshots unchanged; identical with and without geology (24 months, 2 seeds) |
| Ranges hold their confidence | 90% | `tests/property/test_m18_estimates.py`, 30 seeds (grade after 8/20/40 holes, sample, tonnage) |

Tuned (`geology.*`, `exploration.*`; before → after in the brief's Decisions 8–9). T2 is read per dollar of discovery spend (Decision 10, for review); per dollar of all spend it is 1.42x on the combined code, under the band's 1.5x. M17's §33.6 targets re-run on the combined code: history 0 months off, phone +7.3% at the lithium peak, hedging +3.1 to +3.3 points, cheapest power 0.85x, shocks 7-10 of 10 seeds per good with the longest run above 3.0 at 24 months; golden snapshots unchanged.

## M19: mining operations (§35.6)

### M19 Mines (2026-11-09, v3 lane A; merges before M20)

`tools/m19_targets.py` (`tst/balance/m19.py`; nightly `tests/balance/test_m19_balance.py`). T1-T2: on each seed, up to three mines per commodity (copper, lithium, cobalt, NdPr) built in January of 2012-2020 (by seed) on definitive studies whose NPV midpoint is positive, full crews of skill 12, run to the end of their lives (events answered: investigate, state partner, keep running, benefit agreement).

| Target | Band | Seeds 1-10 | Seeds 11-40 |
| --- | --- | --- | --- |
| T1 good bets on average, bad ones often | median IRR 10-20%; >= 25% below 5% | 10.1%; 32% (75 mines) | 10.9%; 28% (220 mines) |
| T2 copper costs | median AISC $1.5-3.0/lb; high grade in the bottom quartile | $2.19/lb; highest-grade quartile's median $1.68 < bottom quartile's top $1.93 (14 mines) | $2.20/lb; $1.53 < $1.88 (49 mines) |
| T3 accidents at real rates | 0.1-0.5% a mine-year at average safety; skill 15 <= 0.6x skill 8 | open pit 0.20%, underground 0.40%, brine 0.10%; 0.53x | same (the formula's exact expectation) |
| T4 nationalization bites | an event hits a high-risk region's mines in 2026-2039 on 3-7 of 10 seeds | 5 of 10 (lithium mines in Africa and Latin America) | 16 of 30 (53%) |
| T5 integration steadies costs | BOM-cost volatility 2021-2024 <= 0.5x a spot buyer's | 0.11 median, 0.13 at most (8 seeds) | 0.12 median, 0.16 at most (24 seeds) |
| T6 nothing else moves | a company that never mines plays exactly as before | golden snapshots unchanged; identical with and without the mining phases (24 months, 2 seeds) | — |

Tuned (`mining.*` only; before → after in the brief's Decision 21): `sustaining_share` 0.02 → 0.07, `overrun.definitive` [0, 0.3] → [0, 0.5], `overrun.pre_feasibility` [0, 0.45] → [0, 0.55], `nationalization.monthly_base` 0.0045 → 0.0035, `accident.skill_slope` 0.04 → 0.07.
## M26: the founder's life, part 2: personal investing (§37.6)

`uv run --project backend python tools/m26_targets.py` (10 seeds; nightly `tests/balance/test_m26_balance.py`).

| Target | Value | Band |
| --- | --- | --- |
| 1 Angel skew ($250k into every new startup for 10 years) | median 0.13x; top decile 17.4x (90th percentile 9.1x); portfolio 2.69x | < 1.0; > 10x; 0.8-3.0 |
| 2 Known founders (5-year survival) | 34% vs 23%: 1.48x | >= 1.3x |
| 3 Family office 2010-2025 | index 32.0%/yr; balanced 29.2% (largest miss 3.7 points); aggressive/conservative vol 2.56x | within 4 points; >= 1.5x |
| 4 Insider trading | investigated on 10 of 10 seeds | 6-10 |
| 5 Nothing else moves | identical on 3 of 3 seeds; goldens unchanged | identical |

Tuned: `angel.round_dilution` 0.2 -> 0.12; `family_office.mandates` (conservative 0.3 -> 0.4, balanced 0.6/0.01 -> 0.95/0.005, aggressive vol 0.02 -> 0.03). Target 1's top decile is its mean (M26 brief, decision 16).

## M21: fabs and process nodes (§38.5)

### M21 Fabs (2026-11-09, v3 lane A)

`tools/m21_targets.py` (`tst/balance/m21.py`; nightly `tests/balance/test_m21_balance.py`). Fabs are ordered through `build_fab`, staffed by fab engineers at skill 12 (topped up when they leave) and, where a run measures a running fab, finished at once and paid for; a process lead as if researched (T4: exactly the node's need). T1 and T6 read seeds 1-10; T3-T5 seeds 1-3; T2 the quote.

| Target | Band | Value |
| --- | --- | --- |
| T1 history holds | every foundry on each node's dossier date, every seed | 0 misses on 10 seeds |
| T2 the edge is expensive | 5 nm, 50,000 starts: $15-25B with overrun; 28 nm under $6B | $16.9-21.2B; $4.75-5.94B (January 2021, 0-25% overrun) |
| T3 use decides | IRR > 12% at 80%+ use at the edge; < 5% at 50% use or two nodes behind | 12.5%, 12.7%, 13.8% at 80%; -0.0%, 0.3%, 1.7% at 50%; 2.5%, 2.7%, 4.1% two nodes behind |
| T4 yield learns | 35-50% to 80%+ within 24 months at skill 12 | 35% to 80% in 24, 21, 23 months |
| T5 own fabs pay a chip company | 10-30% lower chip cost at high use, with the node's quality | AI accelerator $322/$320/$321 against $420 on a TSMC 5 nm contract (23.3-23.7% cheaper) at 84-86% use; +1.6-1.8 cap points |
| T6 nothing else moves | M12b's foundry prices through 2025 within 10% | 0.00% (the factor is exactly 1); golden snapshots unchanged |

Tuned (`fab.*` and `nodes.yaml` capital only; the brief's Decision 13): `fixed_share` 0.09 → 0.06, `price_decay` 0.12 → 0.145, `yield.learn` 0.07 → 0.075, 28 nm capital $4,500 → $4,400.

## M20: refining and wafers (§36.5)

### M20 Refineries (2026-11-09, v3 lane B; on the combined code with M19's mines)

`tools/m20_targets.py` (`tst/balance/m20.py`; nightly `tests/balance/test_m20_balance.py`). Plants are ordered through `build_refinery`, staffed by process engineers at skill 12 (topped up when they leave), finished at once and paid for; semiconductor grades have a process lead, as if researched. T1-T2 read seed 1 (history prices are the same on every seed); T3 seeds 1-3; T4 seeds 1-10.

| Target | Band | Value |
| --- | --- | --- |
| T1 thin margins (North America, input at spot, 2015-2025, after the ramp) | each kind's median 2-15%, wider in shocks | smelter 8.0% (-30% to +65%), semiconductor poly 8.1%, solar poly 8.0%, wafers 14.0% (+7% to +17%), lithium 8.0%, cobalt 8.0%, rare earths 8.0%, gallium 8.0%, germanium 8.0% |
| T2 power decides smelters | cheapest-power region 20-40% below Europe a tonne | South and Southeast Asia 25.8% below (mean 2015-2025) |
| T3 control pays for chipmakers | own wafers 10-25% below market; 100% allocation in shortages | 14.8%, 15.4%, 12.8% below; 100% in 2021-2022 against a spot twin's 70% |
| T4 by-products matter in bans | group's chip mix within 10%; spot buyer's at least +30% | 9 gallium export bans on 8 of 10 seeds; the mix's gallium cost (M20 decision, for review): group 0.0% to +0.0%, spot +62% to +156%. The whole mix: group -20% to +36%, spot -2% to +64% |
| T5 nothing else moves | a company that never refines plays exactly as before | golden snapshots unchanged; a fabless company without a wafer plant pays exactly M12b's wafer price |

Tuned (`refining.*` only; the brief's Decisions 2, 5 and 6): `overrun` [0, 0.4] → [0, 0.25], wafer plant capex $250 → $150 per wafer a year, lithium concentrate share 0.65 → 0.55, each recipe's `other_cents` from in-game runs (8% median, wafers 14%). M19's §35.6 targets re-run on the combined code: T1 10.1% median IRR, 32% below 5%; T2 $2.19/lb; T3 0.20/0.40/0.10%, 0.53x; T4 5 of 10 seeds; T5 0.11 median, 0.13 at most; T6 unchanged.

## M22: geopolitics and export controls (§39.4)

### M22 World (2026-11-09, v3 lane B; recorded before M21's merge, re-run on the combined code)

`tools/m22_targets.py` (`tst/balance/m22.py`; nightly `tests/balance/test_m22_balance.py`). The target-2 company sells a quality-80 AI accelerator to device makers in North America and East Asia (15 account executives in each, East Asia's remote from Shenzhen), with East Asia's customers sized so China (55% of its demand) is 30% of revenue, on a TSMC wafer contract; the loss is against the same seed with the October 2022 rules removed. Seeds 1-10.

| Target | Band | Value |
| --- | --- | --- |
| T1 history holds | every dossier §5 rule on its date on every seed; tension history to 2025 | 41 rules x 10 seeds = 410/410 on their dates (suspended ones from their détente); tension history holds |
| T2 controls bite | 15-30% of revenue lost Oct 2022-Sep 2023; 5-15% with a compliant variant | 23.2%-29.0%; with a variant 10.5%-10.8% |
| T3 bans hit supply | gallium from China only 30-80% dearer in 2024-2025 than from a non-China source | 41% on every seed (China-only over a Dowa offtake; history prices are the same on every seed) |
| T4 influence helps licences | approval at influence 80 at least 1.2x that at 0 | 26.1% and 31.6% over 2,000 drawn decisions (x1.21; the formula's x1.24) |
| T5 tariffs cost | China-assembled devices sold in North America cost 8-20% more from 2019 | 2017-2018 0%, 2019 8.8%, 2020-2025 13.2% (the US's 88% of North America's demand x 10% then 15%) |
| T6 after 2025 | an escalation and a détente in 2026-2039 on 7-10 of 10 seeds | 8 of 10 |
| T7 nothing else moves | a software-only company plays exactly as before | yes: the same ledger, snapshots, events and products with and without M22's data (60 months from 2018; fast test 24 months) |

T7 re-measured by M23b (product manager ruling from M23a, 2026-11-11): (a) the software company's own books, snapshots and decisions are identical, and (b) every company's books are identical before October 2022. M23a's export controls on rivals legitimately move rivals' books from then on. The nightly reads yes on the combined code.

Tuned (`geopolitics.*` only; the brief's Decisions): `escalation.base` and `detente.base` 0.008 → 0.013 (T6: 5 of 10 → 8 of 10); `variant.keep` 0.7 added (T2 with a variant: 3.2% → 10.8%); blocked customers wind down at `exit_rate` 0.25 a month (T2: 33.7% → 23.9% on seed 1).

## M23b: v3 balance (§43, §30.7, §31–§39)

### v3 final (2026-11-12, v3 lane B; on the combined code with M23a and M23c)

`tools/v3_targets.py` (`tst/balance/v3.py`, `tst/balance/strategies_v3.py`).
- Weekly jobs: `weekly-v3-shocks`, `weekly-v3-integration`, `weekly-v3-long` and `weekly-v6-integrator`, plus v2's `weekly-v1`, `weekly-v1to4`, `weekly-v5` and `weekly-v6`.
- Seeds 1–10. Run 43381860624 on the branch, merged with M23a, M23c, M29 and M23r; I1–I3 on 30-year runs of `v3.PLAYED`.

| Target | Band | Value |
| --- | --- | --- |
| I1 integration pays (margin) | full_integrator − devices_regions at year 30, +3 to +10 points | **−0.0 points: known miss (M28)**. Year 20, for information: −3.1. Against steady_regions: +0.1 at year 30, −13.3 at year 20 |
| I2 integration pays (size) | full_integrator ARR ÷ devices_regions at year 30, 0.9–1.4× | 1.08×. Year 20: 1.02×. Against steady_regions: 1.00× and 0.91× |
| I3 no dominant strategy | full_integrator wins at most 4 of 10 (year-30 founder value) | 0 (foundry 5, research_heavy 3, mineral_baron 1, steady_regions 1). Year 20: 0 |
| S1 lithium spike | an unhedged phone's peak unit-cost rise, 2021–22 vs 2020, at least +3% | +7.3% |
| S2 gallium ban | an unhedged chip maker's output cut, at least 5% | 22.8% median, cost +1.0%, 10 of 10 seeds |
| F1 foundry demand | a 28 nm fab with foundry contracts at 70%+ use within 36 months on 7 of 10 | 10 of 10 (month 1 on every seed) |
| L1 eras after 2025 | an era arrival 2026–2039 in chip_design, devices, infrastructure and ai | all, on every run |
| L2 chains stay contested | rivals alive in every chain category, December 2039 | every category, every run |
| L3 prices stay in their bands | a commodity index outside [1/3, 3]: longest run 2026–2039, at most 36 months | 28 months (polysilicon) |
| L4 the whole chain by year 15 | full_integrator orders mine, converter, wafer plant and fab by December 2024 | printed: 1 of 10 (only the lithium mine is late; the rest is ordered 2020–2023) |
| V6 extended | a 2039 full-integrator group turn under 1.0 s | 586–650 ms |
| V1–V6 (§30.7) | as recorded under M15a | V1 4 strategies win over 30 seeds; V2, V4 and V6 met; V3's AI arm (+0.9 points), V5.cells (69–72%) and V5.cats are known misses (M23) |
| §35.6 mines (M19) | as recorded | T1 median IRR 10.1%, 32% below 5%; T2 AISC $2.19/lb; T3 met; T4 5 of 10; T5 0.11; T6 yes |
| §38.5 fabs (M21) | as recorded | 5 nm 50k $16.9–21.2B; 28 nm $4.75–5.94B; IRR 12.5–13.8% at 80% use; yield 35% → 80% within 24 months; own fab 23–24% cheaper; nothing else moves (0.00%) |
| M16 T3, T4 (§31.9) | as recorded | identical to M16's record: T3 integrated spin-offs down on 3 of 10 (miss); T4 revenue 7 of 10 in band (seeds 1, 2, 4 above), cash 9 of 10; T5 10 of 10 |

No balance key was tuned.
- I1 is structural: in December 2039 subscriptions are 100% of both groups' revenue and cost of goods 0.2–0.3% (compute 22%, marketing 19%), so an own fab 23–24% cheaper a chip cannot move group margin by points.
- M21's fab capital costs and lives stay (§38.5).
- The scripts were changed under rule 2 (the brief's Decisions 10 and 11).

## M27a: automation everywhere (§40.10)

`tools/m27_targets.py`, nightly `tests/balance/test_m27_balance.py`, 10 seeds, measured 2026-11-14 on `m27a-automation`. Each seed forks its steady game at stage 3, hires the six seats and five area leads senior (every skill at the arm's score), and plays 60 months in which the founder only approves proposals and pitches whose central case is positive and refills seats and areas.

| Target | Value | Band | Result |
| --- | --- | --- | --- |
| 1 median ARR at 60 months, spread (score 15) / steady + regions script | 1.18 | 0.85–1.2 | pass |
| 2 score 8 / score 15: median ARR; logged mistakes | 0.64; ×5.3 | ≤ 0.8; ≥ 2× | pass |
| 3 every area to one owner / spread, median ARR | 0.35 | ≤ 0.9 | pass |
| 4 proposals a month (median); other inbox items a month (median, no digest) | 1.0; 10.0 | ≤ 2; ≤ 10 | pass |
| 5 founder energy left unspent, mean | 95% | ≥ 80% | pass |

Tuned keys (target 1, from 1.40 at the first full reading; 3.2 before the cadence keys existed): `automation.research_every_months` 12 → 36, `regions_every_months` 24 → 48, `research_budget_bp` 800 → 400. `price_band` 0.10 → 0.05 was tried and moved nothing (1.27 → 1.26), so it stays.

§27.5 re-run after one-off pitches stopped going ahead on Holiday (same date and branch): target 1 7/10 (was 8/10), target 2 1.40 (was 1.68), target 3 +31 points (was +46), target 4 1.7 a year, target 5 in band on 7 or more seeds, target 7 0.86 (was 1.10). All in band; no measurement changed.


## M43a: market sizes and saturation (§54.4)

`tools/m43a_targets.py` (`tst/balance/m43a.py`): dynasty games to December 2069 (M37's family game, full_integrator), seeds 1-4, on the final keys. Target 2 judges 2025's served revenue (Reece, 2026-11-17; the M43a brief, decision 2).

| Target | Reading | Band | Result |
| --- | --- | --- | --- |
| T1 markets past their ceiling, any year to 2069 | 0 | 0 | pass |
| T1 technology served revenue / world GDP, largest year | 11.6% (2039; addressable 49.9%) | <= 15% | pass |
| T2 2025 served revenue within 0.5-2x published | every category; contract manufacturing 0.02x reported (spare capacity by design) | all | pass |
| T3 growth through the 2060s | every growing category >= 1%; vehicles 0.21% printed (demand set by M38's data) | >= 1% | pass |
| T4 largest money value | 1.48e16 cents (`M37.money` closed) | < 1.0e18 | pass |

## M46: v6 balance pass one

`tst/balance/m46.py`, nightly `tests/balance/test_m46_balance.py`, seeds 1-10, 10 years, on the final keys (`products.marketer_lift` 0.03, `marketer_lift_cap` 0.3, `marketer_lift_from_mk` 200; weekly 45286501844 and 45295911564, nightly 45295915764).

| Target | Reading | Band | Result |
| --- | --- | --- | --- |
| Listed capital: planner / idle 10-year ARR, median paired | 1.063x (1.037x without the lift) | >= 1.05x | pass |
| M10b.T1 spacing: shortest critical gap, every seed | 6-8 months | >= 6 | pass (closed) |
| M27a 40.10 T1 after the lift | 1.19 | 0.85-1.2 | pass |

Known misses after M46 (all owned by M57 unless noted): V4 1.45x, V4.T1.1 0.88-0.90x, V4.T4 +0 months, I1 -0.7 pts, V5.cells 74% / 72%, V5.cats as recorded, M13b.T1 6/10, M22.T2.variant 10.5-20.8%; V3.margin closed (+0.8 pts); V3.ai unmeasured (both AI arms bankrupt, on main too); M37.2069_month owned by the v6 performance pass. Readings that miss on both `main` and M46 (rules 3 and 4) are in the brief's decision 14.

Known misses after M57 (all owned by v7; `known_misses.py`): V3.ai +0.0 pts (now measurable), V5.cells about 75% / 70% and V5.cats 50-62.5% once telecom, finance and media leave the count, I1 -0.3 pts (bound -1.0), V4.T4 +0 months, M13b.T1 6/10, M22.T2.variant 10.6-21.0%, V4.T1.1 0.76-0.95x and V4 1.53x (past their bounds on `main` after M57r; bounds kept), V4.T2 5, M54.T5 14.3% (24-month forwards), M52.economy_2100 352-461x below int64 (bound 333x), M51.T2 three rules. Closed: V3.ai.survival, V4.T1.2, M9.spread.africa (and M60 closed the two turn-time rows). Red on `main` and not listed (rule 3): V1 and V2.wins, V4.T1.3, V5.T1, M50 target 2: the M57 brief, decisions 7 and 9.

Known misses after M61 (`known_misses.py`; the brief's decisions 2-4): owned by M62, the rival field's: V5.cells 73% / 69% (bound moved to 31.3% empty, research_heavy's reading on main and M61), V5.cats 62.5%, M51.T2.hard_rivals. Owned by M67: V3.ai, I1 -0.3 pts, V4.T4 +0 months, M13b.T1 6/10, M22.T2.variant 10.6-21.0%, V4.T1.1 0.82-0.92x (bound moved to 0.817x), M54.T5 14.3%, M52.economy_2100, M51.T2.no_acquisitions (0.4% rise) and no_automation, V1 and V2.wins (research_heavy 6 of 10), and, red on `main` too and carried at M61's readings (Reece, 2026-12-02): V4.T1.3 0.89x, V5.T1.ev_integrator 0.70x, V5.T1.space_and_defence 0.896x, M50.T2.rounds (a 7.4% rise). Closed: V4 (1.30x, the CMO at 10% of revenue) and V4.T2 (at most 4 of 10). Printed, not asserted: M31 T3's own store 4.1%.

Known misses after M67r-A (`known_misses.py`; the brief's decisions 20-22; Reece, 2026-12-09: recorded at their readings for M67, not tuned): nightly 48218990112 on sim-core 0.6 with both review-11 lanes. New, owned by M67: M13b.stage3 6/10 seeds, M13b.T5 6/10, M17.T5 germanium 5/10, M19.T1 9.76% median IRR, M21.T3 11.36% at 80% use. Moved to their readings: M50.T2.rounds (a 33.3% rise), M50.T2.failures (0x; now fails only when unmeasurable), M54.T5 12.785%. Passing again: M8 support (1.121), M27 T1, M37 target 1. Seed variance, no row (rule 4): M51 target 1's ev_maker, 9/10 on seeds 1-10 and 24/30 on 11-40 (`main` 8/10 and 22/30).

## M67: v7 balance and polish

The balance scripts play v7's sensible player (`tst/balance/sensible.py`): contract talks (renewals, raise requests and counters to known approaches on seniors), kept promises, mentoring by a mentor shown at mentoring 4 or more, one-to-ones with unhappy seniors, and price-war answers. Mentoring's keys moved so real staff teach (q_mid 6 -> 2, q_span 10 -> 8, time_cost 0.10 -> 0.04; PM note 2026-12-10), and a beyond-2070 goods rule closed M52's 2100 economy. Readings on branch nightly 48716107256 and weekly 48716110469 (b08fd35) against `main`'s nightly 48479220388 and weekly 48479223395 (acc561a):

| Target | `main` | M67 | Band |
| --- | --- | --- | --- |
| T2 wins per strategy (seeds 1-10) | research_heavy 5 | research_heavy 6 | each <= 6 |
| V1 most wins (seeds 1-10) | 6 (known) | 6 (known) | <= 5 |
| V1 strategies with a win over 30 seeds | 4 | 3 (v8 row) | >= 4 |
| V2 research_heavy / steady_regions ARR (local, seeds 1-10) | 1.40x | 1.30x | 1.0-1.4x |
| M63 T3 a good pair's growth | n/a (no pair) | 1.52x | >= 1.3x |
| M52 2100 economy below int64 | 261-334x | 1,486-1,655x | >= 1,000x |
| M13b T1 / T5 / stage 3 | 9 / 6 / 10 of 10 | 8 / 7 / 10 of 10 | >= 7 |

Known misses after M67 (`known_misses.py`, all owned by v8; the brief's decisions 6-8). Closed: M13b.T1, M13b.stage3, M13b.T5, V4.T1.3 (0.99-1.03x), V3.margin, M31.T3 (6.7%), M51.T2.hard_rivals (a 10.6% drop), M52.economy_2100. Carried at their readings: V3.ai -0.1 pts, I1 -0.1 pts, V4.T4 +0 months, M22.T2.variant 10.6-21.0%, V5.T1.ev_integrator 0.77-0.93x, M50.T2.rounds (a 33.3% rise) and failures (0x), M54.T5 12.8%, M51.T2.no_acquisitions and no_automation (no drop), V1 and V2.wins (research_heavy 6 of 10), M46.listed_capital (a 4.5% lift), M17.T5 (germanium 5/10), M19.T1 9.76%, M21.T3 11.36%. Bounds at `main`'s worst printed shard, where `main` reads worse than the earlier bound (Reece, 2026-12-11): V4.T1.1 0.75x, V5.T1.space_and_defence 0.88x. New: V1.30 (3 strategies; Reece, 2026-12-12), V4.T2 (litho_bet 6 of 10, as `main`), V5.T1.cloud_first (`main`'s 0.69x; branch 0.71x), M51.T1.ev_maker (9 of 10, as `main`; 24/30 on seeds 11-40 at M67r-A), and seed luck on seeds 1-10 that passes or matches `main` on 11-40: M13b.T3 (-3 points; +26.9 on 11-40, `main` +20.9), M17.T3 (seed 3's 2.93 points; `main` itself misses on 11-40), M24.T3 (blitzscale 4 of 10; 17/30 on 11-40, `main` 18/30).

## M68: v8 balance pass one

The sensible player complies with a store removal the month it shows and spends no marketing on an operating system; mentoring and contract-talk keys meet 68.9; power's queue threshold (10 MW) makes grid power bind; mines, fabs and commodities tuned to their own targets (the brief's decisions 2-5).

| Target | `main` | M68 | Band |
| --- | --- | --- | --- |
| V4.T1.1 platform_owner / devices_regions (seeds 1-10, 11-20, 21-30) | 0.89x, 0.91x, 0.79x | 1.02x, 1.05x, 0.98x | 0.90-1.40x |
| V5.T1.cloud_first (six shards) | 0.71-1.09x | 0.95-1.12x | 0.90-1.40x |
| V4.T4 months earlier (three shards) | +0, +0, +0 | +69, +68, +68 | >= 12 |
| V1 most wins / V2.wins (seeds 1-10) | research_heavy 6 | research_heavy 4 | <= 5 / <= 4 |
| V1 strategies with a win over 30 seeds | 3 | 4 | >= 4 |
| 68.9 T3 mentoring pairs' growth (seeds 1-10) | x1.06 | x1.26 | >= x1.2 |
| 68.9 T5 talks' median gap to market value, every strategy | 9-10% | 6.3-8.1% | within 10% |
| M19 T1 median mine IRR | 9.8% | 10.9% | 10-20% |
| M21 T3 IRR at 80% use, lowest seed | 11.4% | 12.4% | > 12% |
| M17 T3 hedge, lowest seed / T5 germanium | 2.9 / 5 of 10 | 3.1 / 6 of 10 | >= 3 / 6-10 |

Known misses after M68 (`known_misses.py`, all carried in v8 at their readings, bounds unchanged; the brief's decision 6). Closed: V1, V1.30, V2.wins, V4.T1.1, V4.T4, V5.T1.cloud_first, M13b.T3, M17.T3, M17.T5, M19.T1, M21.T3, M24.T3, M46.listed_capital. Carried: V3.ai -0.1 pts, I1 -0.5 pts, V4.T2 (litho_bet 5 of 10), V5.T1.ev_integrator 0.78-0.91x, V5.T1.space_and_defence (0.88x on one shard), M22.T2.variant 10.6-21.0%, M50.T2.rounds and failures, M51.T1.ev_maker (9 of 10), M51.T2.no_acquisitions and no_automation, M54.T5 12.8%. Seed luck on seeds 1-10 that passes on the wider seeds for `main` and M68 alike, no row (rule 4): M27 40.10 T1 1.36, M10 target 2 4.92 points, M13b.T5 6 of 10, V4's CEO ratio 1.44x, V5.T1.robotics_first 0.896x on shard c2 (1.067x over seeds 1-30; the brief's decision 7). S2 stays printed (decision 5).

Known misses after M71 (`known_misses.py`, owned by v8; Reece, 2026-12-20; the M71 brief's decision 16): P20's fix (a listed company raises no private round or SAFE) took away the scripts' post-IPO down rounds. M24.T3 reopened at blitzscale 1 of 10 (`main` 6 of 10), and M10.T2 is new at +0.97 points on M71 merged with M71r-A (`main` +5.4; +1.9 before that merge). With only `fundraising.listed_problem` switched off, the merged code reads 8 of 10 and +5.8. M10d.blitzscale (formulas.md 15.7 target 6) is new at 0.42 staff a year lost to rivals (`main` 0.55; nightly 50697252329): seed 5 alone moves, and it reads `main`'s 0.55 with the check off. Red on `main` too at the time (rule 3): M13b.T5 6 of 10 and M27 40.10 T1 1.36, both since given rows by M71r-A.

Known misses after M71r-A (`known_misses.py`, owned by v8; review 12 ruling 1: "red by decision" ends; the brief's decisions). Met on the branch and now read as a row, so a miss fails: M10 target 2 (+5.8 founder points). New, at their readings: M27 40.10 T1 (1.228x, inside main's 1.356x; the automated arms renew only), M13b.T5 (6 of 10, as `main`) and E2.morale (seed 7's +4.05 points; seed variance, 1 of 30 seeds out on seeds 11-40 for `main` and the branch alike). Tightened to their readings: V4.T2 (5 of 10), V5.T1.ev_integrator (0.80x, signed score), M51.T2.no_acquisitions (no drop).

Known misses after M72 (`known_misses.py`, new rows owned by v8 at M72's readings; the brief's "Decisions made"): M50b's and M50c's targets are now nightly tests (`tests/balance/test_m72_early_starts.py`), so their carried misses get rows. All four are red on `main` too (rule 3): M50b.T2.goal (Survive the bust won on 10 of 10; `main` 10 of 10), M50c.T1.rivals_2000 2.771x (`main` 2.824x), M50c.T1.rivals_2008 1.413x (`main` 1.453x), M50c.T3 (1 of 10 listers fail; `main` 0 of 10). Reported, not judged (M50b decision 14, M50c decision 17): the campaigns reaching their last month (an exception still fails) and 60.11 T4's slowest month (turn time is `make check-timing`'s). After M72's wage index and dated world, re-measured by Reece's ruling (M72 decision 15): M70.T2 23% of months (`main` 34%; seeds 11-40 16% and 21%), M26.T2 0.93x (`main` 1.31x; seeds 11-40 1.17x and 1.26x). M24.T3 read 4 of 10 on M72 (`main` 6; seeds 11-40 12/30 and 15/30), within the row M71 reopened at 1 of 10. With M71r-A and M71 merged in (M72 decision 17; Reece, 2026-12-21): M8.support 1.0765x (`main` 1.086x) and M11.T2 1.0979x (`main` 1.12x) are new rows, M27.T1's row moves to 1.471x (`main` 1.227x), and M50c.T3 reads 0 of 10 (as `main`).

Known misses after M73 (`known_misses.py`, owned by v8; nightly 52115152499 and weekly 52115154585; the brief's "Decisions made"; no band or bound widened). Closed, 14 of 26: M50.T2.rounds 40.6% fewer, M70.T2 36.2%, M26.T2 1.83x, M10.T2 +6.30 points, M10d.blitzscale 0.57, M51.T1.ev_maker 5 of 10, E2.morale 1.31 points, M50b.T2.goal 7 of 10, M8.support 1.0804x, M27.T1 1.12x, M13b.T5 7 of 10, M11.T2 1.123x, M54.T5 15.1% and V5.T1.space_and_defence 0.94-1.05x over six shards. Carried, 12: V3.ai 0.0 pts, I1 -0.3 pts, M22.T2.variant 10.7-21.1%, V4.T2 (litho_bet 5 of 10), V5.T1.ev_integrator (0.84x on one shard of six; 1.01x over seeds 1-30), M50.T2.failures 0.294x, M50c.T1.rivals_2000 2.771x, M50c.T1.rivals_2008 1.413x, M50c.T3 0 of 10, M51.T2.no_acquisitions and no_automation 0.0%, M24.T3 1 of 10. Red in the weekly with no row: V4.T1.1 and V4.T1.2 just under 0.90x on one shard each, red on `main` too (rule 3; 0.903x and 0.946x over seeds 1-30, `main` 0.919x and 0.994x), and M34 target 4 at 4% on seeds 1-10 (32.1% on seeds 11-40, `main` 34.3%).

Four targets judged on seeds 1-30 (Reece, 2026-12-28; M73's follow-up 2). First full weekly on that rule, and the first since M76-M78 merged: 52403618347, on `main` at 8466db6a plus the measurement change (no game code, data or band differs, so every reading is `main`'s).

| Target | Seeds 1-30 | Band | |
|---|---|---|---|
| V4.T1.1 / .2 / .3 | 0.99x / 0.91x / 1.05x | 0.90-1.40x | met |
| I3 | 9 of 30 | at most 12 of 30 | met |
| V5.T1 ev_integrator / life_sciences / robotics_first / cloud_first / space_and_defence | 1.03x / 1.05x / 1.06x / 1.09x / 0.98x | 0.90-1.40x | met; ev_integrator's known-miss row closed, 11 carried |
| M34 target 4 | 10% (mean $1.51B to $1.37B) | 30-60% | missed, no known-miss row |

M34 target 4: seeds 1-10 alone read 5%, so the old measure misses too. Thirty seeds are still noisy: resampling them puts the cut between -43% and 40% (95%). On seeds 1-10 `defiant` had 19 of 32 EU cases dismissed and `careful` settled 23 of 29 at 40% of the fine; over all thirty seeds `defiant` paid nothing on 10 and `careful` paid something on every one.

Red in the same weekly and not this change's: V4.T2 (litho_bet 6, 5 and 6 of 10 against the row's 5; M73 3, 4 and 5), V1 and V2.wins (research_heavy 6 of 10), V2 (1.48x), and the two V6 timing tests (a critical event open at December 2039 leaves a standard campaign stuck; fixed 2026-12-30).

Decided 2026-12-30 (Reece): M34 target 4 stays red, with no known-miss row, until the next balance milestone tunes it with V4.T2, V1, V2 and V2.wins. First key to try: `regulation.fines.settle_share` (0.4).
