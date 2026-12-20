# M71r-B: Review 12's guards and CI (lane D)

**Goal:** a green check means everything ran and passed on the first attempt. Skipped nightlies, re-runs, skipped timing guards, unbalanced shards and guards that can't fail all go.

**Findings:** `docs/reviews/review-12-consolidated.md` items **26–28 and 31** · **Rulings:** 9 (and review 11 ruling 5) · **Depends on:** `m70-done` · **Lane:** D (engineering), alongside M71, M72 and M71r-A

## Lane

- Its own session, in its **own clone or worktree**, on its own branch from `main`.
- CLAUDE.md §9's decision rules apply. Never widen a band or bound; never re-run a failed check to get green.
- Every playtest bug fixed here first gets a test that reproduces it (ruling 8).
- **No fixed merge order:** the first ready merges first; the others merge `main` and re-run their guards.
- Branch: `m71r-b`.
- **Owns:**
  - `.github/workflows/`, the Makefile's test targets;
  - `tests/unit/test_ci_shards.py`, `test_weekly_targets.py`, `test_known_misses.py`'s owner check, `test_m35a_dmath.py`, `money_guard.py`, `test_m67r_b_budget.py`'s lock guard;
  - `frontend/src/lib/nav.test.ts`;
  - `tools/*_targets.py` exit codes;
  - docs (CLAUDE.md §5 and §6, the roadmap's rounds, comments).
- **Must not edit:** game code, data or balance.

## Sub-tasks (commit after each)

1. **Nightly and release** (item 26):
   - a scheduled nightly compares with the last completed nightly's head commit, and an all-skipped run is neutral, never success;
   - `tag-milestone` and `release` require a first-attempt success of `check`, `e2e` and `compare` on the exact commit, from a push to this repository;
   - `## v7.1.0` moved above `## v6.0.1`.
2. **Timing and shards** (item 27):
   - `check (timing)` fails, never skips, without its saves, and refuses stale saves;
   - the shard guard predicts from CI's measured durations and warns at 70%;
   - shard counts tied to the matrices by a test.
3. **Guards that can fail** (item 28): each guard named in item 28 gets a planted-failure test and is fixed until it fails on it:
   - list-form `pytestmark`;
   - M68 T5 requiring talks;
   - the owner check against tags, not the roadmap's text;
   - redirects asserting each target renders;
   - platform maths (any `np.*`, `math.*`, `pow` and `statistics` in `tst/sim`);
   - money names and unwrapped draws;
   - the budget lock by AST;
   - every target tool's exit code;
   - reorder tests for all 17 kinds;
   - the turn guard for `*_until`;
   - the draw guard across `tst/conversations` and API views.
4. **Docs drift** (item 31): CLAUDE.md's shard counts, the roadmap's rounds, stale key comments, CLI help and comments against code.
5. **Close-out:**
   - a nightly and a weekly that run everything;
   - CHANGELOG;
   - merge with `Milestone-Tag: m71r-b-done` and confirm the tag.

## Acceptance criteria

- [ ] Every guard in item 28 fails on its planted failure.
- [ ] A skipped nightly, a re-run or a missing timing save can't produce green.
- [ ] `check`, `e2e` and `determinism` green on the first attempt; merged with `Milestone-Tag: m71r-b-done`.

## Decisions made

1. **A skipped nightly ends cancelled, not neutral.** GitHub can't conclude a workflow run "neutral". When a scheduled nightly finds `main`'s head equal to the head of the last nightly that ran (`nightly (balance)` not skipped, success or failure), its `nightly (neutral)` job writes the reason to the summary and cancels the run (`tools/ci_gate.py nightly`). A dispatched nightly always runs.
2. **Ruling 9's gate in one place.** `tools/ci_gate.py commit SHA` passes only if `check.yml`'s `check`, `e2e.yml`'s `e2e` and `determinism.yml`'s `compare` each succeeded on `run_attempt == 1`, `event == push`, `head_branch == main`, from this repository, on exactly `SHA`. `tag-milestone` runs when any of the three completes (concurrency per commit) and the last to finish tags. `release` uses the same gate. Checked live: `main`'s 203ed61 passes. M67r-B's merge 45b1d117 fails, because check run 48088046635 is attempt 2 and `compare` failed. So **`m67r-b-done` was tagged off a re-run.** It is recorded here; the tag is not moved (never move a tag).
3. **Timing saves are built on a miss, by the engine they time.** The cache key is `timing-save-N-<hash>` of `backend/tst`, `backend/data`, `backend/migrations`, `backend/uv.lock` and the three save tools. `check.yml`'s `timing save (N)` jobs build on a miss (about an hour, within their 180-minute limit). `check (timing)` restores the exact keys with `fail-on-cache-miss`, and `TST_REQUIRE_TIMING_SAVES=1` turns a missing save into a failure. Cost: a pull request that changes the engine or data waits up to an hour longer for `check`. `timing-saves.yml` is now dispatch-only. The branch's first run found a bug in this: the save step hashed `backend/tst` again after the build had written `__pycache__` there, so the 2069 save was kept under `timing-save-2069-4502bc…` while `check (timing)` asked for `…-2f7377…` and failed (run 50559224686). Each job now hashes once, right after the checkout and excluding `__pycache__`, and `key_problems` in `test_m71r_b_timing_and_shards.py` fails on the old shape (planted test). The fix was pushed as a new commit, not a re-run.
4. **Twelve shards and a pooled weight (sub-task 2).**
   - Readings: 29 complete 11-shard CI runs. Shard 1 ran 20.9 minutes at the median and 28.5 at most, because it held `test_m48_balance.py::test_59_4_targets_2_and_3` (652 s locally, `m48.run(jobs=4)` on 2 cores). The other shards' median was 12.5, their p95 17.3 and their maximum 18.6.
   - Weight: `POOLED_CHECK` gives that test 3.5x, fitted at about 3.3x from shard 1's excess, and `shard_weight` is shared by the split and the guard.
   - Predicted 12-shard split: shard 1 holds M48 alone, and the slowest shard is 19.1 of 30 minutes (64%).
   - `CHECK_FACTOR` stays 28.3 / 66.2 = 0.428, which matched the plain shards' p95.
   - The new measured guard reads `backend/tests/check_shard_minutes.json`. It warns until five runs of the current split are recorded, then judges the slowest real minutes, warning at 70% and failing at 90%.
5. **M68 T5 needs talks.** `T5_MIN_TALKS` = 5 closed talks per hiring strategy per occasion, before the gap (at most 0.10) is judged. `do-nothing` closes none by design and is the only strategy exempt (`NO_TALKS`). The nightly's fewest was 8 (bootstrap-frugal, raises). This adds no balance key: it is a script constant in `tst/balance/m68.py`, as `T5_WITHIN` is.
6. **Owners by tag.** A known miss's owner milestone is open until its `mX-done` tag exists, and must be named by a brief or the roadmap. A version owner (`v8`) is open until `vN.0.0`. Every CI job that runs the check tests fetches the `m*-done` and `v*` tags. All current rows say `v8`, which this accepts. Ruling 1's re-owning to a named milestone is M71r-A's (follow-up 1).
7. **Guard hits in game code are listed, not fixed (this lane may not edit game code).**
   - Money guard: 15 hits from the widened names and unwrapped draws are triaged in `test_money_guard.TRIAGED`, each a rate, ratio, score or weight and none posting float money. Each entry must still exist (a test fails once its line goes).
   - Turn guard: 7 hits from `*_until` and `*_since` are listed in `test_m57r_a_turn_guard.KNOWN` with owner M72 (item 24, negative-turn and early-start bugs): `cli.py`'s `suspended_until` and `grounded_until`, `api/refining_views.py`'s `curb_until`, `mining/risk.py`, `space/flights.py`, `automation/chain.py` and `balance/strategies_v3.py`. One more entry (the editor's `spec.deadline`) is marked "not a turn".
8. **Target tools.**
   - Every `tools/*_targets.py` must exit with `main()`'s result, and `main` must return a judged code.
   - 16 tools whose reports judge nothing (m10b-m17, m19, m24, m27, m27b, m28) are listed as readings only. The guard checks that their reports print no verdict word; the nightly's `tests/balance` judge their targets.
   - The guard found m20 (prints MISSED) along with the five the review named, so m18, m20, m21, m22, m26, m36, m37, m47, m50 and m53-m55 now exit 1 on a miss. m22 judges only targets 1 and 7, the ones its report judges.
   - m51 and m52 return their codes instead of raising inside `main`.
9. **Redirects render.** `nav.test.ts` renders the real `Moved` element under App.tsx's live route patterns, with `Navigate` mocked so the static render shows the target. A redirect must send `?q=1#h` intact, and the target URL must render exactly the route it names. A live route matching by parameter does not count, so `people/power` landing on `people/:personId` fails.
10. **Reorder tests.**
    - The eight kinds review 12 named are covered in `test_m71r_b_stream_keys.py`, 19 tests in all.
    - Each was proved to fail when its key is made a list position, then restored byte for byte. The robotaxi operators' case was re-checked by hand.
    - Plant types are reversed only: an inserted type has no balance entry. `incumbents.yaml` (189 names) and `entrants.yaml` (37 names) are pinned append-only.
11. **Docs and help.**
    - `--start-year`'s help and the API's description are built from `START_YEARS`, so 1995 shows and the two can't drift again (regenerated `frontend/src/api`).
    - M68's `MONTHS` is 120 as built. The brief's "61 months" is corrected in the brief, not the code, because changing it would change how M68's target is measured.
12. **The branch's CI readings.**
    - `check` run 50575131070 on c163ef37 was green on its first attempt. The twelve shards took 9-17 minutes: shard 1, with M48 alone, 11 (it was 21-28); the slowest, shard 6, 17 of 30 (57%).
    - `check (timing)` restored `timing-save-{2069,2100}-2f7377…` and timed both saves: 9 passed, none skipped. The 2069 month's median was 1,427 ms and the 2100 month's 1,441 ms, wall time before runner adjustment; the guards passed.
    - The first run (50559224686, on 363381d5) failed on the stale release test (fixed in 6a3443d1) and the timing key bug (decision 3). Both were fixed by new commits, not re-runs.
13. **The nightly and the weekly, dispatched on the branch.**
    - Nightly 50559573711 (363381d5): `nightly (balance)` and seven of ten shards passed. The failures were the stale release test in `durations (check 3/4)` (fixed since) and three inherited misses (rule 3), each with the same reading on `main`'s nightly 50470449949 (2df3c38b), as M70 recorded (its decision 15).
    - Weekly 50559575528 (363381d5): two failures, `weekly-v1to4` and `weekly-m43-c2`. Rule 3: clean `main` (9093f002) gives the same readings, `weekly-v1to4` run locally and `weekly-m43-c2` dispatched alone on `main` (weekly 50585930474, 3 h 20).
    - Every inherited miss below goes to the next v8 balance pass. None is added to `known_misses.py`.

    | Guard | This branch | `main` |
    | --- | --- | --- |
    | M10 target 2, debt saves dilution | 4.92 (at least 5) | 4.92 |
    | M13b.T5 (§27.5) | 6/10 seeds | 6/10 seeds |
    | M27 §40.10 (`test_40_10_targets`) | 1.3562 (at most 1.2) | 1.3562 |
    | V4 ceo / steady_regions median ARR (`test_v1_to_v4_ten_years`) | 1.44x (0.85-1.4x) | 1.44x (local run of `weekly-v1to4`, 40 minutes) |
    | V5.T1.robotics_first ARR / devices_regions, December 2039, seeds 26-30 (`weekly-m43-c2`) | 0.90x, trailing year 1.05x (0.90-1.40x) | 0.90x, trailing year 1.05x |
14. **Local runs.**
    - `tests/unit` passed apart from the stale release test (since fixed), 3,028 passing. The frontend's 248 tests passed.
    - `make e2e` passed its first 140 of 218 tests, with no failure, before the 90-minute limit set for this session stopped it. The pull request's `e2e` runs all 218.

## Follow-ups

1. Ruling 1: re-own the `v8` known-miss rows to a named milestone (M71r-A or the v8 balance pass); the owner check already enforces whatever is named.
2. Fix the 7 turn-guard hits (M72, item 24), then drop them from `KNOWN`.
3. After this merges, re-record `backend/tests/check_shard_minutes.json` once five 12-shard `check.yml` runs exist (`python3 tools/ci_measure.py --check-out backend/tests/check_shard_minutes.json --check-runs 10`); until then the measured guard warns.
4. The readings-only target tools could judge their own targets, as the newer ones do, so a manual run says pass or fail.
5. `power/rivals.py`'s chain-company plant key `(4, text_key(chain))` has no reorder test (needs the world-chain fixture).
