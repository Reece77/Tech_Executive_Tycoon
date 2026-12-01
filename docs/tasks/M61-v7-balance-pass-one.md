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
| M37 52.5 T1 pre-2040 hashes, M32 history (nightly shard 4) | every run differs after turn 0 | identical | 1-3 | FAIL: M56 changed the state digest, not results |
| M50 60.3 T2 rounds clause (nightly shard 2) | -7% (5/26 vs 12/67) | >= 40% fewer | 1-10 | FAIL |
| M50 60.3 T2 failures clause | 1/18 vs 0/5 (no ratio) | >= 2x | 1-10 | unmeasurable, printed |
| M31 T3 own store (nightly) | 4.1% of revenue (M57) | >= 5% | 1-10 | not reached: its shard was cancelled; M57's reading |
| M51.T2.no_acquisitions | 3.7% rise (M57) | bound 3% | 1-10 | not reached: its shard was cancelled; M57's reading |
| nightly shards 1, 5, 6 | cancelled at the 180-minute limit | finish | - | FAIL: timing (main's own nightly on `dca4502` is the comparison) |
| every other nightly and weekly job | green | - | - | ok |

The 15 `v7` rows at the start: V3.ai, V5.cells, V5.cats, I1, V4.T4, M13b.T1, M22.T2.variant, V4.T1.1, V4, V4.T2, M54.T5, M52.economy_2100, M51.T2.hard_rivals, M51.T2.no_acquisitions, M51.T2.no_automation.

## Follow-ups

(filled in by the session)
