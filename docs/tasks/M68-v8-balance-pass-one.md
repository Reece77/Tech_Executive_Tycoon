# M68: v8 balance pass one

**Goal:** clear the 25 known misses that v7 left to v8, starting with the two that are red on `main` (V4.T1.1 and V5.T1.cloud_first), and fix the three v7 design weaknesses M67 found: mentoring that rarely teaches, contract talks that favour the player, and the sensible player's retention of researchers favouring research_heavy.

**Inputs:**
- `backend/tst/balance/known_misses.py`: 25 rows owned by `v8`: V1, V1.30, V2.wins, V3.ai, V4.T1.1, V4.T2, V4.T4, V5.T1.ev_integrator, V5.T1.space_and_defence, V5.T1.cloud_first, I1, M13b.T3, M17.T3, M17.T5, M19.T1, M21.T3, M22.T2.variant, M24.T3, M46.listed_capital, M50.T2.rounds, M50.T2.failures, M51.T1.ev_maker, M51.T2.no_acquisitions, M51.T2.no_automation, M54.T5;
- M67's "Decisions made" and "Follow-ups" (V1.30 and V2.wins share one cause; the S2 worker-minutes row is printed, not gated);
- the PM's notes to M67 of 2026-12-10 (mentoring, contract talks, sensible-player changes made to fit a band);
- playtest 7 notes, if Reece adds them while this runs.

**Depends on:** `m67-done` · **Lane:** A, alongside review 12 (read-only) and M50c (lane B).

## Rules

- **Never widen a band or a bound to pass** (Reece, 2026-11-28). If a band is wrong, show why with evidence and **stop and ask**.
- **The game before the script.** Where a target moved because the sensible player does something a real player would, tune the game. Change the script only when it does something a real player wouldn't, and record why a player wouldn't.
- CLAUDE.md §9's rules apply; no re-runs to green.
- History to 2025 holds (M28's fingerprint, M43a's bands, M50b's 2000–2009 fingerprint).

## Lane

- Its own session, in its **own clone or worktree**, on branch `m68-balance` from `main`.
- **Owns:** `backend/data/balance.yaml` and data files' tunable keys, `tst/balance/**`, `known_misses.py`, `docs/balance-targets.md`.
- **Must not edit** M50c's pre-2000 data or start code.
- Merge `main` often.

## Sub-tasks (commit after each)

1. **Readings:** the nightly and weekly on the branch: one table of every row's reading, band and seeds (1–10 and 11–40), separating seed luck (rule 4) from real misses.
2. **The red rows first:** V4.T1.1 (platform owner) and V5.T1.cloud_first.
3. **v7's design weaknesses:**
   - **mentoring:** a typical company's seniors should include some who can teach. Tune the mentoring skill distribution, the threshold or the mentor's output cost until a sensible player's mentor pairs gain at least the §68.9 target on seeds 1–10 without hand-picked saves;
   - **contract talks:** a sensible script's talks land within 10% of market value on median (§68.9) for every strategy, not just on average;
   - **research_heavy's dominance** (V1, V1.30, V2.wins): the shared cause M67 named.
4. **The rest of the rows,** grouped by system.
5. **The S2 worker-minutes row:** gate it with a bound, or explain why it stays printed.
6. **Every row closed or carried:** met (row removed), or kept with an updated numeric reading, a reason and an owner (`v8` while v8 runs).
7. **Close-out:**
   - one last full nightly and weekly on the branch, with the table;
   - CHANGELOG;
   - merge with `Milestone-Tag: m68-done` and confirm the tag.

## Acceptance criteria

- [x] V4.T1.1 and V5.T1.cloud_first green; at least half the 25 rows closed; every remaining row with a current reading.
- [x] Mentoring and contract talks meet §68.9 for a sensible player on seeds 1–10.
- [x] No band or bound widened; history holds.
- [ ] `make check`, `make check-timing`, `determinism` and CI `e2e` green on the first attempt; merged with `Milestone-Tag: m68-done`.

## Decisions made

1. **Sub-task 1, the readings table (main's engine).** Nightly 49011715547 and weekly 49011717771 ran on this branch at b8adff8, whose engine and data are `main`'s (8664ebe adds docs only), so they are `main`'s readings. Seeds 1-10 unless named; the weekly's V4 shards are seeds 1-10, 11-20 and 21-30, its M43 shards a1-c2 seeds 1-5 … 26-30.

   | Row | Reading on `main` | Seed luck (rule 4) |
   |---|---|---|
   | V1 | research_heavy 6 of 10 (steady_regions 3, acquirer 1) | |
   | V1.30 | 3 winners over 30 seeds (steady_regions 10, research_heavy 17, acquirer 3) | |
   | V2.wins | research_heavy 6 of 10 | |
   | V3.ai | score 0.001 (-0.1 points) | |
   | V4.T1.1 | 0.89x, 0.91x, 0.79x (seeds 1-10, 11-20, 21-30) | red on 1-10 and 21-30: not luck |
   | V4.T2 | litho_bet 6 on seeds 1-10 and 21-30 | |
   | V4.T4 | +0 months on all three shards (60 and 48 on two seeds) | |
   | V5.T1.ev_integrator | 0.85, 0.93, 0.78, 0.91, 0.79, 0.77 (a1-c2) | |
   | V5.T1.space_and_defence | 1.00, 1.00, 0.90, 1.00, 1.05, 0.88 | one shard at the floor |
   | V5.T1.cloud_first | 1.04, 0.97, 1.09, 1.03, 0.71, 0.96 | one red shard (c1, seeds 21-25) |
   | I1 | -0.1 points at year 30 | |
   | M13b.T3 | -3.3% | |
   | M17.T3, M17.T5 | 0.001; 1.000 | |
   | M19.T1 | 9.8% median IRR (0.002) | |
   | M21.T3 | 0.006 | |
   | M22.T2.variant | 10.6-21.0% | |
   | M24.T3 | 4 of 10 (2.000) | |
   | M46.listed_capital | 0.005 | |
   | M50.T2.rounds, .failures | 0.733; 2.000 | |
   | M51.T1.ev_maker | 1.000 | |
   | M51.T2.no_acquisitions, .no_automation | 0.100; 0.100 | |
   | M54.T5 | 12.8% | |
   | S2 (printed) | 159.0 worker-minutes in the balance job, 224.2 inside a shard (< 140) | |

   The v7 weaknesses on `main` (M68's tool `tst.balance.m68`, seeds 1-10): the sensible player's mentoring pairs gain x1.06 against unpaired staff (§68.9 T3 x1.2), and its contract talks close at 1.09-1.10x V on median (T5 within 10%: met only just, and not by every occasion).

2. **Sub-task 2, V4.T1.1 (platform_owner) and V5.T1.cloud_first: script fixes (CLAUDE.md §9 rule 2).** Two things a sensible player does that the scripts did not:
   - **Comply with a store removal at once** (`sensible.store_removals`, 44.5). The removal's critical event already gets the first answer (comply), but it waits for the critical slot (6 months apart) behind takeover bids and activist stakes: on platform_owner's seed 22 an app stayed delisted for about two years. The step complies from the Platforms screen the month an app shows `removed`. M31's target 4 measures a removal **left standing** for 3 months, so `tst.balance.m31.removal` sets the new `NO_COMPLYING` note (without it the target read -42%; with it 40%, as `main`).
   - **No marketing on an operating system** (`strategies_v2.split_marketing`): an OS is a pseudo category with no market, yet it took a third of platform_owner's marketing budget, halving its software revenue by 2015 and delaying its device line by about 15 months. Sold products now share the budget.

   Readings (weekly 49059024876 on 99cb413): V4.T1.1 1.02x, 1.05x, 0.98x on seeds 1-10, 11-20, 21-30 (`main` 0.89x, 0.91x, 0.79x); V5.T1.cloud_first 0.95-1.12x on all six shards (`main` 0.71x on one). Both closed.

3. **Sub-task 3, v7's design weaknesses (own keys, rule 1).** Tool `tst.balance.m68` and nightly test `tests/balance/test_m68_balance.py` (seeds 1-10, every founder-played strategy, 61 months; as built, the talks' window is `MONTHS` = 120, V1's ten years: M71r-B, review 12 R12-58):
   - **mentoring:** `mentoring.q_mid` 2 → 0, `q_span` 8 → 6, `r_span` 20 → 10. Before, the sensible player's own pairs (mentors reading mentoring 3.5-4.6, relationships +1 to +15) grew mentees x1.06 against unpaired staff; after, x1.258 overall, x1.237-1.289 by strategy (§68.9 T3 x1.2). M63's nightly T3 reads x1.52.
   - **contract talks:** `careers.contract.spread` 0.10 → 0.06. Before, talks closed at a median 1.09-1.10x V by strategy; after, the median |gap| is 6.3-8.1% for **every** strategy (§68.9 T5: within 10%).
   - **research_heavy's dominance:** no research key changed (M61's finding stands: every key that takes it to 4 wins takes 21.8 target 2 below its band). With sub-tasks 2-4, integrator wins 2 of 10 and research_heavy 4 (nightly 49052209184; a local run on 1b47e56 the same), and over 30 seeds four strategies win (steady_regions 8, research_heavy 14, acquirer 4, integrator 4; weekly 49059024876). V1, V2.wins and V1.30 closed; V2's ARR ratio 1.26x (1.0-1.4x).

4. **Sub-task 4, the rest by system (own keys, rule 1).** Each from a local run of the target's own tool with only that system's keys changed, the other targets of the same tool re-read:
   - **power:** `power.queue.min_mw` 20 → 10. At 20 no steady cloud company's data centre (2.5-10 MW) ever queued, so power never bound (V4.T4 +0 months on every shard). At 10 a 2,000-CU centre (10.08 MW) queues: V4.T4 +69, +68, +68 months (weekly 49059024876; congested DCs 365-397 against 376-396). Closed. V4.T1.2 0.98x, 1.04x, 1.34x (in band).
   - **mines:** `mining.sustaining_share` 0.07 → 0.06: 35.6 target 1's median IRR 9.8% → 10.9% (10-20%); 35% below 5% (≥ 25%); copper's AISC $2.37/lb (1.5-3.0); targets 3-6 met. M19.T1 closed.
   - **fabs:** `fab.slot.discount` 0.90 → 0.93 (slots sell nearer the node's market price): 38.5 target 3 at 80% use 11.6%, 12.6%, 11.4% → 12.6%, 13.7%, 12.4% (> 12%); at 50% use and two nodes behind at most 2.3% (< 5%); target 5's own fab 23.4-23.8% cheaper (10-30%). M21.T3 closed. `fab.fixed_share` 0.06 → 0.05 closed it too (12.5%), but the final nightly 49110213957 showed it took M51's `under_controls` scenario to 9 of 10 sensible wins (63.4 target 1: 3-8; `main` 6): cheaper running lets every seed's 7 nm fab pay. Back at 0.06 it reads 6, and with the slot discount 7 (a local run of the scenario's ten seeds), so the slot discount replaced it.
   - **commodities:** `commodity.mixes.device_bom.share` 0.033 → 0.035 and `commodity.shocks.supply_disruption.monthly` 0.003 → 0.005: 33.6 target 3's lowest seed 2.9 → 3.1 points (≥ 3), target 2's phone +7.3% → +7.8% (3-8%), target 5's germanium 5 → 6 of 10 seeds (every good 6-10; at 0.0035 germanium stayed at 5), the longest run above 3.0 21 months either way. M17.T3 and M17.T5 closed.
   - **met without a change of their own** (nightly 49052209184; a local M13b run on 1b47e56): M13b.T3 +19 points (+10), M24.T3 blitzscale 6 of 10 (≥ 6), M46.listed_capital a 7.0% lift (≥ 5%). Closed.

5. **Sub-task 5, S2 stays printed.** Its reading is wall time on whichever runner the job lands on: 153-160 worker-minutes on `main`'s nightlies at M67 and 159.0 at sub-task 1, 134.5 on this branch's nightly 49052209184, and 224.2 for the same runs inside a parallel shard. A gate would pass or fail by runner (rule 5); turn time is gated by `make check-timing`'s runner-adjusted budgets (M60c). The reason is written beside `S2_BUDGET` in `tst/balance/report.py`.

6. **Sub-task 6, every row closed or carried.** Closed (13 of 25): V1, V1.30, V2.wins, V4.T1.1, V4.T4, V5.T1.cloud_first, M13b.T3, M17.T3, M17.T5, M19.T1, M21.T3, M24.T3, M46.listed_capital. Carried in v8 at their readings, bounds unchanged: V3.ai -0.1 pts, I1 -0.3 pts, V4.T2 litho_bet 5 of 10 (seeds 1-10 and 21-30; 4 on 11-20), V5.T1.ev_integrator 0.80-0.93x, V5.T1.space_and_defence 0.88x on one shard (0.97-1.15x on the others), M22.T2.variant 10.6-21.0%, M50.T2.rounds (a 33.3% rise) and failures (0x), M51.T1.ev_maker 9 of 10, M51.T2.no_acquisitions and no_automation (no drop, 569.0 both), M54.T5 12.8%. `tests/unit/test_known_misses.py` and `test_m67r_b_guards.py` follow the list (closed rows now fail on any miss).

7. **Seed luck on seeds 1-10 (rule 4, treated as rule 3; no `known_misses.py` row).** Guards that `main` passes on seeds 1-10 but this branch misses, while both pass on the wider seeds:

   | Guard (band) | Branch, seeds 1-10 | `main`, seeds 1-10 | Wider seeds, `main` / branch |
   |---|---|---|---|
   | M27 40.10 T1 (≤ 1.2) | 1.36 | 1.05 | 11-40: 1.13 / 1.14 |
   | M10 target 2, debt saves dilution (≥ 5 points) | 4.92 | passes | 1-40: 6.2 / 5.9 |
   | M13b.T5 (≥ 7 of 10 seeds) | 6 | 7 | 11-40: 24 / 24 of 30 |
   | V4 ceo / steady_regions (0.85-1.4x) | 1.44x | 1.29x | 11-40: 1.28x / 1.23x |
   | V5.T1.robotics_first, shard c2 (seeds 26-30; 0.90-1.40x) | 0.896x (0.900x at sub-task 2) | 1.02x | 1-30: 1.112x / 1.067x (the six shards' saved runs, weekly 49011717771 and 49110216545) |

   The nightly and weekly print these red until the next balance pass (v8's next milestone) takes them; they are not required checks.

8. **Sub-task 7, the last nightly and weekly** (nightly 49140906719 and weekly 49140909165 on db5266d, the merge head's engine; `check` and `determinism` green on it):

   | Row | Band | M68 | Verdict |
   |---|---|---|---|
   | V1 / V2.wins (seeds 1-10) | <= 5 / <= 4 | research_heavy 4 (steady_regions 3, integrator 2, acquirer 1) | closed |
   | V1.30 | >= 4 | 4 (steady_regions 8, research_heavy 14, acquirer 4, integrator 4) | closed |
   | V3.ai | +3 to +10 pts | -0.1 pts (local ten-year table on 1b47e56; no V3 key changed since) | carried |
   | I1 | +3 to +10 pts | -0.3 pts | carried |
   | V4.T1.1 | 0.90-1.40x | 0.99x, 1.01x, 0.97x | closed |
   | V4.T2 | <= 4 | litho_bet 5, 4, 5 | carried (bound 6) |
   | V4.T4 | >= 12 months | +69, +68, +68 | closed |
   | V5.T1.cloud_first | 0.90-1.40x | 0.95-1.12x on all six shards | closed |
   | V5.T1.ev_integrator | 0.90-1.40x | 0.80-0.93x | carried |
   | V5.T1.space_and_defence | 0.90-1.40x | 0.88x on c2, 0.97-1.15x on the others | carried |
   | M13b.T3 | >= +10 points | met (the test fails first on M13b.T5, decision 7; +19 on 1b47e56) | closed |
   | M17.T3 / M17.T5 | >= 3 / 6-10 | seed 3's 3.1 / germanium 6 | closed |
   | M19.T1 | 10-20% | 10.4% | closed |
   | M21.T3 | > 12% | 12.6%, 13.7%, 12.4% | closed |
   | M24.T3 | >= 6 | 6 | closed |
   | M46.listed_capital | >= 5% | a 7.0% lift | closed |
   | M22.T2.variant, M50.T2.rounds, M50.T2.failures, M51.T1.ev_maker, M51.T2.no_acquisitions, M51.T2.no_automation, M54.T5 | as listed | at their recorded readings | carried |
   | 68.9 T3 / T5 (M68's tool) | x1.2 / within 10% | x1.258 (x1.237-1.289 by strategy) / 6.3-8.1% median gap, every strategy | met |
   | M63's 68.9 targets | as listed | x1.52 mentoring, 0.07 talks, all met | met |
   | M51 under_controls | 3-8 of 10 | 7 | met |
   | S2 (printed) | < 140 | 122.2 worker-minutes | printed |
   | M31 target 4, removal loses | 30-50% | 41% | met |

   History holds: M28's fingerprint and M31's history (weekly-v4-systems), M43a's bands (weekly), M50b's 2000 and M50c's 1995 worlds (nightly). Red, as decision 7 records: M10 target 2 (4.92), M13b.T5 (6 of 10), M27 40.10 T1 (1.36), V4's CEO ratio (1.44x), V5.T1.robotics_first on c2 (0.896x).

## Follow-ups

- The four seed-luck guards of decision 7 (M27 40.10 T1, M10 target 2, M13b.T5, V4's CEO ratio): v8's next balance milestone, on seeds 1-40.
- The critical-event slot can hold a store removal behind takeover bids for up to two years: a player would see the removal on the Platforms screen at once, but the event's own timing may deserve a design look (urgent kinds jumping the queue).
- V4.T2's litho_bet (5 of 10 on seeds 1-10): cheaper fab running costs (decision 4) help it; a later pass may weigh fab returns against the other v4 strategies.
- V5.T1.ev_integrator (0.78-0.91x) and I1 (-0.5 pts) remain structural: the car line's spend and a fab's small share of a 2039 group's costs.
