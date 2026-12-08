# M59b: The nightly at scale (engineering)

**Goal:** the nightly and weekly suites finish inside their limits again, so v7's lanes can read their guards (CLAUDE.md §9 rules 2 and 7). The same tests run; none is weakened.

**Why (from M61):** nightly shards 1, 5 and 6 were cancelled at the 180-minute limit on M61's runs, so M31's T3 and M51's T2 weren't reached. M61's turn-time readings also sat at the 1,000 ms line (M52's 2101 month 1,006 ms adjusted; the 2039 integrator's worst month about 1.9 s raw), and runner noise decides pass or fail. · **Depends on:** `m61-done` · **Lane:** engineering, alongside M62, M63 and M65 (touches only workflows, the Makefile's test targets and timing harnesses)

## Rules

- M59's rules: the same tests run (counts equal), none skipped, retried or loosened, and no job's limit lengthened.
- Results unchanged: no engine change except where sub-task 3 finds a slow step, and then with identical results (rule 6).

## Sub-tasks (commit after each)

1. **Measure:** each nightly and weekly test's duration on CI from the last five runs, and the slowest 20.
2. **Shard by measured time:** the nightly in as many shards as needed for each to finish under 60% of its limit, balanced as M59's check shards are, with a guard that warns at 70% and fails at 90%. The same for the weekly's long parts.
3. **Timing noise:**
   - the turn-time guards measure on a calibrated runner (M60's factor), taking the median of three repeats for the worst month as well as the median month;
   - if a month is truly over 1,000 ms alone, profile and make the slow step proportional, with identical results (rule 6);
   - the 2039 integrator's worst month first.
4. **Close-out:**
   - a full nightly and weekly on `main`'s code that finishes, with the table;
   - `docs/ci.md`, CHANGELOG;
   - merge with `Milestone-Tag: m59b-done` and confirm the tag.

## Acceptance criteria

- [x] Every nightly and weekly job finishes under its limit with the same tests.
- [x] The turn-time guards read the same verdict on three consecutive runs of the same code.
- [ ] `check`, `e2e` and `determinism` green; merged with `Milestone-Tag: m59b-done`.

## Decisions made

### Sub-task 1: the measurement (2026-12-03)

`tools/ci_measure.py --runs 5` (the `gh` CLI; not run by CI) read the last five completed nightly and
weekly runs. Nightly test seconds come from each shard's `durations-backend-nightly-*` artifact.
Every nightly test runs with `-n auto` (4 xdist workers on the public repo's 4-vCPU runner) while 58 of
the 132 start a process pool of `os.cpu_count()` workers themselves, so up to 16 processes share four
cores: `test_balance_targets` took 100-127 minutes inside a shard and `make balance`, the same runs
alone, 28-55. The seconds below are those contended times.

#### Nightly: the slowest 20 of 132 tests (seconds, CI)

| Test | Median | Min | Max | Runs |
| --- | ---: | ---: | ---: | ---: |
| `tests/balance/test_m37_balance.py::test_52_5_targets_2_to_4` | 7829 | 7247 | 8411 | 2 |
| `tests/balance/test_m51_balance.py::test_63_4_targets_1_and_2` | 6822 | 6152 | 7492 | 2 |
| `tests/balance/test_balance_targets.py::test_balance_targets` | 6315 | 5999 | 7619 | 3 |
| `tests/balance/test_m32_balance.py::test_targets_2_to_5` | 5351 | 5025 | 6375 | 3 |
| `tests/balance/test_m55_balance.py::test_65_8_targets_2_to_5` | 4991 | 4756 | 6485 | 5 |
| `tests/balance/test_m37_balance.py::test_52_5_target_1_nothing_moves_before_2040[standard]` | 4925 | 4037 | 6875 | 5 |
| `tests/balance/test_m36_balance.py::test_45_8_targets` | 4665 | 3597 | 5166 | 5 |
| `tests/balance/test_m37_balance.py::test_52_5_target_1_same_code_differential[standard]` | 4393 | 3711 | 6465 | 5 |
| `tests/balance/test_m20_balance.py::test_36_5_targets` | 4185 | 3840 | 4942 | 3 |
| `tests/balance/test_m37_balance.py::test_52_5_target_1_same_code_differential[dynasty]` | 4093 | 3154 | 4354 | 5 |
| `tests/balance/test_m26_balance.py::test_37_6_targets` | 3892 | 3625 | 5105 | 5 |
| `tests/balance/test_m53_balance.py::test_62_5_targets_2_to_4` | 3836 | 3075 | 5277 | 5 |
| `tests/balance/test_m37_balance.py::test_52_5_target_1_nothing_moves_before_2040[dynasty]` | 3494 | 3465 | 4457 | 5 |
| `tests/balance/test_m14_balance.py::test_28_9_targets` | 3479 | 2802 | 4849 | 5 |
| `tests/balance/test_m11_balance.py::test_21_8_targets` | 3452 | 2633 | 3862 | 5 |
| `tests/integration/test_event_balance.py::test_event_balance` | 2959 | 2394 | 4110 | 5 |
| `tests/balance/test_m27_balance.py::test_40_10_targets` | 2905 | 2373 | 4128 | 5 |
| `tests/unit/test_hiring_phases.py::test_acceptance_gap_over_1000_seeded_offers` | 2828 | 2499 | 3583 | 5 |
| `tests/balance/test_m32_balance.py::test_history_holds_on_every_seed` | 2692 | 2184 | 3668 | 5 |
| `tests/balance/test_m37_balance.py::test_a_short_dynasty_run_repeats` | 2419 | 2112 | 3629 | 5 |

Sum of medians: 148631 s (41.3 test-hours).

#### Nightly: job minutes, last 5 runs (6197d27, 9620c04, 28d6217, 10a9131, d02ef2b)

| Job | Median | Max | Runs (minutes, conclusion) |
| --- | ---: | ---: | --- |
| nightly (nightly-ci SHARD=1) | 180 | 180 | 166, 180 cancelled, 180 cancelled, 180 cancelled, 137 |
| nightly (nightly-ci SHARD=6) | 132 | 180 | 180 cancelled, 180 cancelled, 105, 109, 132 |
| nightly (nightly-ci SHARD=4) | 116 | 161 | 146, 104, 116 failure, 94 failure, 161 failure |
| nightly (nightly-ci SHARD=2) | 148 | 161 | 157, 114, 116, 161 failure, 148 failure |
| nightly (nightly-ci SHARD=5) | 121 | 157 | 121, 150, 114, 157 failure, 115 failure |
| nightly (nightly-ci SHARD=3) | 85 | 127 | 73, 75, 127, 90, 85 |
| nightly (balance) | 32 | 55 | 32, 32, 28, 48, 55 |
| durations (e2e 4/4) | 26 | 36 | 26, 26, 36, 26, 22 |
| durations (e2e 1/4) | 29 | 34 | 24, 34, 34, 29, 21 |
| durations (e2e 2/4) | 28 | 34 | 26, 34, 31, 28, 27 |
| durations (e2e 3/4) | 22 | 32 | 22, 32, 20, 21, 24 |
| durations (check 2/4) | 19 | 30 | 19, 26, 15, 30, 19 |
| durations (check 3/4) | 20 | 27 | 21, 20, 16, 16, 27 |
| durations (check 1/4) | 17 | 26 | 23, 17, 14, 26, 17 |
| durations (check 4/4) | 17 | 18 | 18, 15, 17, 17, 14 |

#### Weekly: job minutes, last 5 runs (28d6217, d02ef2b, d02ef2b, eeeae13, 6c80f56)

| Job | Median | Max | Runs (minutes, conclusion) |
| --- | ---: | ---: | --- |
| weekly (weekly-v4-a) | 214 | 306 | 212, 306 failure, 217 failure, 181 failure |
| weekly (weekly-v4-c) | 303 | 306 | 306, 301 failure, 171, 306 failure |
| weekly (weekly-v4-b) | 219 | 244 | 225, 212 failure, 244 cancelled, 184 failure |
| weekly (weekly-m43-a2) | 222 | 229 | 223, 198 failure, 229 failure, 220 failure |
| weekly (weekly-m43-b1) | 217 | 223 | 220, 155, 223 failure, 214 |
| weekly (weekly-m43-c1) | 209 | 222 | 203, 222 failure, 214, 132 failure |
| weekly (weekly-m43-b2) | 213 | 220 | 191, 211, 220 failure, 215 |
| weekly (weekly-m43-c2) | 180 | 220 | 162, 197 failure, 220, 132 failure |
| weekly (weekly-v6-s1-4) | 175 | 180 | 175, 180, 132, 175 |
| weekly (weekly-v6-s13-16) | 154 | 180 | 179, 128, 102, 180 |
| weekly (weekly-v6-s17-20) | 133 | 174 | 174, 123, 143, 111 |
| weekly (weekly-v3-integration) | 165 | 172 | 172, 172, 158 failure, 126 |
| weekly (weekly-v6-s9-12) | 117 | 171 | 126, 108, 171, 95 |
| weekly (weekly-m43-a1) | 131 | 152 | 120, 152 failure, 131 failure, 130 failure |
| weekly (weekly-m43-d1) | 110 | 126 | 126, 96, 124, 82 |
| weekly (weekly-m43-d2) | 118 | 125 | 119, 118, 125, 75 |
| weekly (weekly-v6-s5-8) | 108 | 123 | 106, 123, 109, 107 |
| weekly (weekly-v4-systems) | 94 | 99 | 69, 99, 99, 90 |
| weekly (weekly-v1) | 93 | 93 | 93, 93, 88 failure, 93 |
| weekly (weekly-m43-d4) | 64 | 80 | 60, 61, 67, 80 |
| weekly (weekly-m43-d3) | 62 | 79 | 66, 55, 57, 79 |
| weekly (weekly-v3-long) | 58 | 67 | 66, 36, 49, 67 |
| weekly (weekly-v1to4) | 41 | 53 | 37, 45, 53 failure, 37 failure |
| weekly (weekly-m52) | 43 | 53 | 43, 35 failure, 53, 43 |
| weekly (weekly-m37) | 44 | 52 | 44, 52, 44, 35 |
| weekly (weekly-m52-2100) | 42 | 50 | 42, 43, 50, 36 |
| weekly (weekly-m27b) | 44 | 44 | 44, 37, 44, 44 |
| weekly (weekly-v5) | 24 | 37 | 24, 23 failure, 25, 37 failure |
| weekly (weekly-m45) | 27 | 34 | 21, 32 failure, 21 failure, 34 |
| weekly (record-fixture FIXTURE=m45) | 29 | 29 | 29 |
| weekly (weekly-v6-integrator) | 26 | 28 | 28, 21 failure, 28, 24 failure |
| weekly (record-fixture FIXTURE=m37) | 17 | 17 | 17 |
| weekly (record-fixture FIXTURE=m32) | 11 | 11 | 11 |
| weekly (weekly-v6) | 7 | 9 | 6, 9, 6 failure, 9 |
| weekly (weekly-v3-shocks) | 2 | 3 | 2, 3, 2, 3 |


### Close-out on main's code (2026-12-08)

The branch (sub-tasks 1-3) was 97 commits behind `main`; `main` (M62, M63, M65, the timing fixes
#131, the M66 brief) was merged in twice, keeping both sides (the Makefile's `.PHONY` and
`docs/ci.md`'s guard list: M63's check factor and the nightly and weekly lines). No engine code
differs from `main`.

1. **Re-measured on the merged code.** A full nightly and weekly ran twice on the branch (nightly
   runs 47578069342 and 47605990738, weekly runs 47578071284 and 47605992167).
   `backend/tests/nightly_times.json` takes each test's slower reading of the two (a test's
   time varied up to 1.7x between them: `test_m51_balance`'s targets 5,890 s, then 3,521 s), and
   `backend/tests/weekly_times.json` each job's slower minutes, the rule the weekly file already
   used. The plan predicts 83-101 minutes a nightly shard; the slowest is one indivisible test
   (M51's targets, 98 minutes), so 11 or 12 shards predict the same 101 and `NIGHTLY_SHARDS`
   stays 10. The weekly's split stays: every job's slowest reading is at most 192.5 of 360 minutes.
2. **Every job finished inside its limit** (minutes of the limit, the second run's split shown
   first, then the first's):

   | Suite | Limit | Run 47605990738 / 47605992167 | Run 47578069342 / 47578071284 |
   | --- | ---: | --- | --- |
   | nightly, 10 shards | 180 | 45-110 (max 61%) | 54-150 (max 83%, shard 3 on the old times) |
   | nightly (balance) | 180 | 53 | 53 |
   | weekly, unsplit jobs | 360 | 2-192 (max 53%) | 2-192 (max 53%) |
   | weekly play halves | 360 | 64-156 (max 43%) | 73-157 (max 44%) |
   | weekly judges | 360 | under 1 | under 1 (the step bug below) |

   For comparison, `main`'s unsplit weekly the same day (run 47657792976, 35e435c) took 323 of 360
   minutes on `weekly-v4-b`. The second nightly's slowest shard (110 minutes, 61%) is just over
   the brief's 60% aim and under the guard's 70% warning; the re-planned split predicts at most
   101 (56%), the single M51 test's floor.
3. **The judge step's bug.** On the first weekly all nine judges failed in seconds: the step ran
   `ls /tmp/tst-v4 /tmp/tst-v5` and the absent folder's exit 2 ended it under GitHub's `bash -e`
   before `make`. Fixed (`|| true` on the listing); on the second weekly every judge ran.
4. **The split judges read what the unsplit shards read.** Three judges fail on the second weekly,
   with exactly the readings `main`'s unsplit weekly (47657792976) gives: V4.T2 on seeds 21-30
   (5 wins for litho_bet, band <= 4), V5.T1.cloud_first on seeds 1-5 (0.85x, band 0.90-1.40x) and
   16-20 (0.88x). Inherited from `main` (CLAUDE.md section 9 rule 3); they belong to the next
   balance milestone. Not added to `known_misses.py`.
5. **An inherited nightly miss.** `test_m46_balance::test_listed_capital_pays` reads 1.019x
   (target 1.05x) on both nightly runs here and on a clean `main` worktree at 2ddd993 (run alone,
   1.019x, failed); `main`'s last nightly before M62 (185edcc) passed it, so M62's rivals moved
   it. Rule 3: recorded, for the next balance milestone. `main`'s weekly also failed
   `weekly-v6-s13-16` with its log expired; it passed in both of this branch's weeklies.
6. **The turn-time guards' verdict repeats.** `check (timing)` ran three times on the same commit
   (c0cac15; check run 47605991697, attempts 1-3), each pass, each guard far from its line
   (runner-adjusted, median of three runs a month):

   | Attempt | Runner (raw M&A month) | M60 2069 median / worst | M60 2100 median / worst |
   | ---: | --- | --- | --- |
   | 1 | 435 ms | 825 / 915 ms | 751 / 881 ms |
   | 2 | 669 ms | 785 / 873 ms | 737 / 851 ms |
   | 3 | 691 ms | 796 / 892 ms | 768 / 886 ms |

   Attempts 2 and 3 drew runners about 1.5x slower, and the adjusted readings moved by at most
   42 ms: the calibration and the median of three hold the verdict. The months over 1,000 ms that
   failed the branch's own check before (2069's worst 1,009 ms, 2100's 1,058) were real; M62's
   timing fixes (#131) on `main` removed them, so sub-task 3 needed no engine change here.
7. **`make check` locally** was stopped at its two-hour background limit in this cloud container
   (a pytest-xdist worker died at 25%); CI's `check` (all nine jobs) is green on every pushed
   commit of the merged branch and is the record.
8. **`main`'s `check (timing)` after the merge (rule 6).** On 7f7e5f4 (job 147198264122, runner
   x0.91-0.95) 2069's December read 1,004 ms adjusted (months [853, 853, 812, 967, 908, 865,
   888, 916, 857, 1004]); 2100 passed (795 / 957). Profiled on a locally built 2069 save (364
   companies), December's own steps were the year-end score snapshot (122 ms a month locally
   against about 17 in other months) and the shareholder letter's ledger read (about 60 ms). The
   snapshot scored each of 167 companies by rescanning every score ever kept (growth) and every
   market (leadership): `snapshot_scores` now picks each company's snapshots and markets out in
   one pass, in the same order, so every float is the same (`tests/unit/test_score.py`: a
   Hypothesis property for leadership and a December compared with the per-company path); the
   step fell to 76 ms. Golden snapshots, the M30 state cache and the determinism tests are
   unchanged. The letter's read is SQLite's join over the player's 40k ledger lines (a larger
   page cache saved 10 ms, a covering index 6 ms for 83 MB more save), so it stays; a cache of
   closed years is a follow-up. This fix's merge carries `Milestone-Tag: m59b-done`.

9. **After merging M67r-B (45b1d11) into this fix (rule 3).** `main`'s own head is red on two
   jobs, neither this fix's:
   - `compare` (Linux against Windows) differs on `full_integrator/2` after turn 97: a last-bit
     `log1p` difference, merged red under Reece's ruling of 2026-12-08 (M67r-B decision 34),
     its fix in a later milestone. It reads the same on this branch.
   - `check (timing)` reads by runner speed. The M&A integrate case is raw time; M60 is
     runner-adjusted:

     | Commit | Runner | M60 2069 median / worst | M60 2100 median / worst | M&A integrate (raw) |
     | --- | --- | --- | --- | --- |
     | `main` 45b1d11 | x1.0 | 957 / 1,071 (December) | 905 / 1,069 (June) | 634 ms |
     | M67r-B 3fbef2b5 (its decision 35) | slow | - | - | 1,009 ms |
     | this branch 429b228 (before M67r-B) | x1.22 | 822 / 886 | 795 / 926 | 639 ms |
     | this branch 429b228 | x1.77 | passed | passed | 890 ms |
     | this branch 384e945 (with M67r-B) | x1.85-1.9 | 832-850 / 911-920 | 772-800 / 873-884 | 1,012-1,039 ms |

     Run alone locally, integrate reads 865 ms (M67r-B read 823 here against 832 on `main`);
     its time is the people phase over about 725 people a month, with no step out of
     proportion. 2100's worst month on `main` is June's bounded candidate prune (M62's batch),
     untouched here. This fix only shortens December: it is not the cause of either reading.

10. **Reece's ruling (2026-12-08): `test_mna_perf` reads runner-adjusted time.** Its three timed
    blocks are each calibrated beside them and divided by the runner's ratio, as M60's months
    are (`tests/calibration.py`), and the guard reads the median of the three against the same
    1,000 ms limit; the scenarios, turns and blocks are unchanged. Locally: brand 302 ms
    adjusted (511-579 ms wall time on runners x1.20-1.92), integrate passing.

## Follow-ups

- The next balance milestone: M46's listed-capital target (1.019x), V4.T2 on seeds 21-30 and
  V5.T1.cloud_first on seeds 1-5 and 16-20 miss on `main` since M62 (decisions 4-5).
- `test_m51_balance::test_63_4_targets_1_and_2` alone takes 59-98 minutes of a nightly shard; a
  shard could drop under 60% for certain only if that test's seeds were split across jobs, as the
  weekly's play jobs do (a test-harness change for a later engineering lane).
- The shareholder letter re-reads the group's whole ledger history each December
  (`tst.db.conglomerate.line_sums`, about 60 ms in 2069 and growing with the years); a closed
  year's sums could be kept once written.
- M60's adjusted worst month reads 873-1,071 ms across runners on near-identical code, higher
  on fast runners (decision 9): the calibration workload may not scale as a month does.
  `test_product_perf` still reads raw time (746 ms on a slow runner, inside its limit).
- The nightly's `durations` job could keep each test's slower reading of the last two runs itself
  rather than by hand.
