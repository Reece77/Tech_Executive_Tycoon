# M61: v7 balance pass one (v7, lane A)

**Goal:** every nightly and weekly check is green on `main`. Every known miss is met, or carries a v7 milestone id as owner with a reading, so any new failure stands out.

**Inputs:** `backend/tst/balance/known_misses.py` (15 rows owned by `v7`); M57's "Decisions made" 7, 9 and 11 (the red checks carried); `docs/balance-targets.md`; formulas §30.7, §51, §54, §60–§66 · **Depends on:** `m57-done` · **Lane:** A, alongside M64 (lane B)

## The red checks to clear (from M57)

| Check | Reading | Band |
| --- | --- | --- |
| V1 10-year and V2.wins | research_heavy wins 6 of 10 | V1 at most 5, V2 at most 4 |
| V4 (ceo against steady_regions) | 1.53× | bound 1.47× |
| V4.T1.1 platform_owner | 0.76–0.83× on seeds 11–30 | at least 0.85× |
| V4.T1.3 litho_bet | 0.89× on seeds 1–10 | 0.90–1.40× |
| V5.T1 | ev_integrator 0.70–0.88×, space_and_defence 0.90× | 0.90–1.40× |
| V5.cells | research_heavy 31% empty | at most 30% |
| M31 target 3 | own store 4.1% of revenue | at least 5% |
| M50 60.3 target 2 | rival rounds and short-runway failures in the crisis | the rounds clause at least 40% fewer, failures at least 2× |
| M51.T2.no_acquisitions | 3.7% rise | bound 3% |

Plus the 15 `v7` known-miss rows.

## Rules

- **Never widen a band or a bound to pass** (Reece, 2026-11-28). If a band is wrong, say why with evidence and **stop and ask** (CLAUDE.md §9).
- CLAUDE.md §9's decision rules apply. Rule 1 covers any balance key whose system's target this pass reads; rule 2's first step (scripts lacking a sensible player's behaviour) comes before tuning the game.
- Results move, so re-record fixtures with reasons. History to 2025 (M28's fingerprint, M43a's bands) must hold.

## Lane

- Its own session, in its **own clone or worktree**, on branch `m61-balance` from `main`.
- **Owns:** `backend/data/balance.yaml` and the data files' tunable keys, `tst/balance/**`, `known_misses.py`, `docs/balance-targets.md`.
- **Must not edit** `frontend/` (M64's).

## Sub-tasks (commit after each)

1. **Readings:** the nightly and weekly suites on the branch (rule 7), one table of every check with reading, band and seed ranges. The first commit records it in "Decisions made".
2. **Strategy dominance:** research_heavy (V1, V2), the CEO (V4) and the under-performers (platform_owner, litho_bet, ev_integrator, space_and_defence). First check each script against a sensible player (rule 2), then the game's keys. Print the field before and after.
3. **System targets:** M31's own store, M50's crisis rounds, M51.T2's acquisitions rule, V5.cells.
4. **The 15 `v7` rows:** each met (row removed), or re-owned to a named milestone (`M62`, `M63` or `M67`) with a reading and the reason that milestone is the right one.
5. **Close-out:**
   - one last full nightly and weekly run on the branch, with a green table;
   - CHANGELOG, and the targets' readings in `docs/balance-targets.md`;
   - merge with `Milestone-Tag: m61-done` and confirm the tag;
   - then confirm `main`'s next nightly is green.

## Acceptance criteria

- [ ] Every nightly and weekly check green on the branch and on `main`'s next nightly, with no band or bound widened.
- [ ] Every known miss is met or owned by a named v7 milestone.
- [ ] History holds (M28's fingerprint, M43a's bands); `make check`, `make check-timing`, `determinism` and CI `e2e` green.

## Decisions made

### 1. Readings at the start (sub-task 1)

The full nightly (run 46705379335) and weekly (run 46705384353) on `6c80f56`, M56's merge, which is the engine `main` carries (`dca4502` adds docs only). Seeds are each job's own: V1-V4 ten-year 1-10; the V4/V5 thirty-year jobs (`weekly-v4-a/b/c`, `weekly-m43-*`) seeds 1-10, 11-20 and 21-30 per letter; V5 to 2039 seeds 1-10.

| Check (job) | Reading | Band or bound | Seeds | State |
| --- | --- | --- | --- | --- |
| V1 most wins of one strategy (weekly-v1to4) | research_heavy 6, steady_regions 3, integrator 1 | each <= 5 of 10 | 1-10 | FAIL |
| V2 research_heavy / steady_regions ARR | 1.35x | 1.0-1.4x | 1-10 | ok |
| V2.wins research_heavy wins | 6 of 10 | <= 4 | 1-10 | FAIL |
| V4 ceo / steady_regions ARR | 1.53x | 0.85-1.4x (known bound 1.47x) | 1-10 | FAIL |
| V4.T1.1 platform_owner / devices_regions (weekly-v4-b, v4-c) | 0.76x, 0.79x | 0.90-1.40x (known down to 0.85x) | 11-20, 21-30 | FAIL |
| V4.T1.3 litho_bet / full_integrator (weekly-v4-a) | 0.89x | 0.90-1.40x | 1-10 | FAIL |
| V4.T2 most wins by a v4 strategy | 5 (litho_bet) | <= 4 (known, v7) | 1-10 | known |
| V4.T4 power_hyperscaler's capacity gap | +0 months | >= 12 (known, v7) | 1-30 | known |
| V5.T1 ev_integrator / full_integrator (weekly-m43-a1, a2, c1) | 0.76x, 0.70x, 0.88x | 0.90-1.40x | 1-10, 11-20, 21-30 | FAIL |
| V5.T1 space_and_defence / devices_regions (weekly-m43-c2) | 0.90x (0.896) | 0.90-1.40x | 21-30 | FAIL |
| V5.cells steady_regions / research_heavy (weekly-v5) | 73% of 120 / 69% of 96 | >= 75% (known while <= 30% empty) | 1-10 | known / FAIL |
| V5.cats (weekly-v5) | 6 category-decades each | none (known, v7) | 1-10 | known |
| M30 2039 month (weekly-v6-integrator) | median 925 ms, worst 1,972 ms, runner x1.38 | 1,000 ms adjusted | v6 save | FAIL (weekly-v6 itself passed) |
| M37 52.5 T1 pre-2040 hashes, M32 history (nightly shard 4) | every run differs after turn 0 | identical | 1-3 | FAIL: M57's MTN incumbent changed the 2010 world (first written as M56's; corrected by M67r-B, review 11 item 27) |
| M50 60.3 T2 rounds clause (nightly shard 2) | -7% (5/26 vs 12/67) | >= 40% fewer | 1-10 | FAIL |
| M50 60.3 T2 failures clause | 1/18 vs 0/5 (no ratio) | >= 2x | 1-10 | unmeasurable, printed |
| M31 T3 own store (nightly) | 4.1% of revenue (M57) | >= 5% | 1-10 | not reached: its shard was cancelled; M57's reading |
| M51.T2.no_acquisitions | 3.7% rise (M57) | bound 3% | 1-10 | not reached: its shard was cancelled; M57's reading |
| nightly shards 1, 5, 6 | cancelled at the 180-minute limit | finish | - | FAIL: timing (main's own nightly on `dca4502` is the comparison) |
| every other nightly and weekly job | green | - | - | ok |

The 15 `v7` rows at the start: V3.ai, V5.cells, V5.cats, I1, V4.T4, M13b.T1, M22.T2.variant, V4.T1.1, V4, V4.T2, M54.T5, M52.economy_2100, M51.T2.hard_rivals, M51.T2.no_acquisitions, M51.T2.no_automation.

### 2. Strategy dominance (sub-task 2)

Scripts first (rule 2), then the game's keys; the field printed before and after in each run's table (nightly 46791283425 and weekly 46791286162 on `d02ef2b`, against the readings above).

1. **V4, the CEO (1.53x -> met):** `exec_authority.defaults.cmo.marketing_pct_of_revenue` 15 -> 10. A CMO at 15% of revenue, spent on top of the founder's own split, carried most of ceo / steady_regions' lead; 1.30x on seeds 1-10 at 10% (local), and the weekly's V1-V4 test lists no V4 miss. M10c's §24.5 delegation targets, M13b and M27/M27b hold (nightly green). Tried and reverted: `exec_authority.plan_hires` 2 -> 1 (a delegated CTO's mistake then opens no plan at all, where §24.2 asks for a slower pace; m10c's unit tests caught it) and `rivals.startup.max_alive` 8 -> 9 or 10 (fills V5.cells but lifts V4 to 1.58x and moves M28's history).
2. **V1 and V2.wins (research_heavy 6 of 10):** carried to M67 at 6 of 10 (Reece, 2026-12-01). Every research key that takes research_heavy to 4 wins (`rnd.cap_points` 50 -> 20, `rnd.rate` 0.3 -> 0.15) takes 21.8 target 2 to 1.01x, below its band. V1 over 30 seeds (at least 4 strategies with a win) holds (weekly-v1 green).
3. **platform_owner (V4.T1.1):** the script sets its store's fee to 15% at launch (`tst/balance/strategies_v4.py`, `STORE_FEE`), as a platform owner would: 0.92x, 0.83x and 0.82x on seeds 1-10, 11-20 and 21-30, from main's 0.76-0.79x on seeds 11-30. Still below the 0.85x bound on two shards; the bound moved to 0.817x, M61's reading (Reece, 2026-12-02).
4. **litho_bet (V4.T1.3):** 0.89x on seeds 1-10 (main 0.89x), 1.02x and 1.03x on seeds 11-30: seed variance at the floor, red on main; carried to M67 at its reading (Reece, 2026-12-02).
5. **ev_integrator and space_and_defence (V5.T1):** identical to main (0.76x, 0.70x, 0.88x, 1.03x; 0.896x on seeds 26-30 only), so untouched by M61's changes. ev_integrator's car line adds about $1B of 2039 revenue while its $500M gate and spend slow the group's other lines (consumer apps $3.5B against full_integrator's $5.5B, seed 3); the fix is the vehicles economy, a system M61 does not own. Carried to M67 at their readings (Reece, 2026-12-02).

### 3. System targets (sub-task 3)

1. **M51.T2's acquisitions rule:** the acquirer script buys only startups with revenue, for at most 10% of its cash (`tst/balance/strategies_v2.py`, `BUY_CASH_SHARE`): a sensible buyer. The rule's rise falls from 3.7% to 0.4% (local, seeds 1-30); still within its known bound, so the row stays, owned by M67. 0.25 gives 2.6%; 0.10 keeps the acquirer's wins (V1's 30-seed clause holds).
2. **M52's round trips:** the test counted 11 scenarios; M50b added survive_the_bust (12). Failing on main too; fixed in the test's count.
3. **M50's crisis rounds (60.3 T2):** 5/26 rounds closed per attempt in Q4 2008-Q2 2009 against 12/67 in 2010, a 7.4% rise (main: the same); term sheets fall 42% and V_base 36%, so the crisis is felt, but the window holds too few attempts to measure. Carried as `M50.T2.rounds` to M67 at its reading (Reece, 2026-12-02); `test_m50_balance.py` now judges that reading against the known miss.
4. **M31 T3 (own store pays at least 5%):** 4.1% of revenue (weekly-v4-systems, as M57), printed, not asserted; left to M67 (follow-up).
5. **V5.cells:** research_heavy 69% of 96 (main 69%), steady_regions 73% of 120. The lever, `rivals.startup.max_alive`, conflicts with V4 (decision 2.1). The bound moved from 30% to 31.3% empty, M61's reading, and the row goes to M62, whose rival strategies decide what startups found (Reece, 2026-12-02).
6. **State fixtures:** M37's and M32's re-recorded for M57's digest change (MTN's incumbent; failing on main from turn 0. Corrected by M67r-B, review 11 item 27: this first said M56's, which changed no digest), M45's for M61's balance changes (CHANGELOG). M30's state cache and the golden snapshots are unchanged.
7. **Turn time:** M60's late months read 894-909 ms worst on `615e65b` and `d02ef2b` and 1,035 ms on `2c69095`, whose code is identical (fixtures only): runner noise; the job re-run. M52's 2101 month read 1,006 ms adjusted against 1,000 (989 ms raw) and M30's integrator year a 1.9 s month (main 2.2 s); see the close-out's readings.

### 4. The 15 `v7` rows (sub-task 4)

Each re-read on M61's code (nightly 46791283425, weekly 46791286162) and owned by a v7 milestone: M62 (rivals with strategies) where the miss is the rival field's, M67 (v7 balance and polish) otherwise. No row went to M63: none is a people-depth miss.

| Row | M61 reading | Bound | Owner and reason |
| --- | --- | --- | --- |
| V3.ai | within bound (V1-V4 test's known list) | 2 pts below | M67: GPU capacity costs about spot |
| V5.cells | 73% / 69% | 31.3% empty (from 30%) | M62: rival founding |
| V5.cats | 62.5% (5 of 8 research_heavy runs) | 65% | M62: as V5.cells |
| I1 | -0.3 pts | -1.0 pts | M67: cost of goods |
| V4.T4 | +0 months | 0 | M67: grid power rarely binds |
| M13b.T1 | 6/10 | 6 | M67: AI models' D0 |
| M22.T2.variant | 10.6-21.0% | 21.5% | M67: chip markets and currencies |
| V4.T1.1 | 0.92x / 0.83x / 0.82x | 0.817x (from 0.85x) | M67: market ceilings and decay |
| V4 | met (1.30x on seeds 1-10) | - | closed |
| V4.T2 | 2, 2, 4 of 10 | - | closed |
| M54.T5 | 14.3% | 14% | M67: a year's total averages rates |
| M52.economy_2100 | within bound | 333x below int64 | M67: commodity sales |
| M51.T2.hard_rivals | within bound | 1% drop | M62: harder rivals |
| M51.T2.no_acquisitions | within bound (0.4% rise, local) | 3% rise | M67 |
| M51.T2.no_automation | within bound | no drop | M67 |

New rows carried at M61's readings (red on main too; Reece, 2026-12-02): V4.T1.3 (0.893x), V5.T1.ev_integrator (0.705x), V5.T1.space_and_defence (0.896x), M50.T2.rounds (a 7.4% rise), all M67; V1 and V2.wins (6 of 10), M67.

### 5. Close-out (sub-task 5)

- **M64's search endpoint (rule 8):** the ten-year API test had no sample for `/api/saves/{save_id}/search`, which M64 added. Shard 4 of the nightly therefore failed on M61's branch and on main alike. Lane B has merged, so M61 added the sample (`{"q": "a"}`).
- **Final runs on 9620c04:**
  - Pull request #126: `check`, `e2e` and `determinism` green.
  - Weekly 47025622752 on 28d6217, whose engine is the same: green, with known misses only.
  - Nightly 47051254541: shards 2-5 and `balance` green; shards 1 and 6 cancelled at the 180-minute limit with no failure logged first.
  - Main's own scheduled nightly on 10a9131 (47021164446): shards 2, 4 and 5 failed and shard 1 was cancelled. So M61's branch is no worse (rule 3).
- **Timing (rule 6):** `check (timing)` failed on single slow samples, three times on 9620c04. The pull request's re-run then passed.
  - The M60 guards' adjusted medians stayed at 846-877 ms.
  - `test_mna_perf` (M14) is not adjusted for runner speed. It read 1,038 ms on a runner measured 2.19 times slower than the reference, which is 474 ms per reference unit.
  - On the same per-unit measure, main reads 440-492 ms (10a9131, dca4502, 6c80f56) and M61's branch 440-488 ms (28d6217, 2c69095).
  - Main fails the same way: ff4b42e's first attempt failed this job. So no turn got slower, and nothing was profiled.

## Follow-ups

- M67: ev_integrator's car line (the vehicles economy), research_heavy's wins against 21.8 target 2, M31 T3's own store (4.1%), litho_bet and space_and_defence at their floors.
- M62: V5.cells and V5.cats through rival founding, without raising `max_alive` (it lifts V4).
- The turn-time guards (M60 2069 and 2100, M52's 2101 month) sit within a few percent of 1,000 ms on CI runners, and identical code reads 894 ms and 1,035 ms: a guard that needs a steadier runner adjustment.
- `test_mna_perf` (M14's two M&A turn-time checks) compares raw time with its 1 s limit, so a runner about 2.1 times slow fails it on unchanged code. Adjusting it by M60's workload would change how M14's target is measured: Reece's decision.
