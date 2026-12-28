# CI

How the pull-request checks run (M59). Locally nothing changes: `make check`, `make check-fast`,
`make e2e` and `make check-timing` run everything on one machine, as before.

## The jobs

| Workflow | Job | Runs | Limit |
| --- | --- | --- | --- |
| `check.yml` (every push and pull request) | `check (shard N/12)`, N = 1-12 (eleven until M71r-B, eight until M67r-B, six until M62, four until M63) | `make check-ci-N`: a twelfth of the backend tests (`-n auto`, `--shard N/12`), plus ruff and mypy (1), the API sync (2) or the front end's lint, types and tests (3); each fetches the `m*-done` and `v*` tags first, for the known-miss owner check (M71r-B) | 30 min |
| | `timing save (2069)`, `timing save (2100)` | M71r-B: looks up the late v6 save for this commit's engine, data and save tools (`timing-save-N-<hash>`), and on a miss builds it (`make timing-save-N`) and caches it | 180 min |
| | `check (timing)` | `make check-timing`: the 9 turn-time budgets, `-n 0`, alone on their runner, with this engine's two late v6 saves restored (`fail-on-cache-miss`; M60, M71r-B) | 30 min |
| | **`check`** | needs every job above; fails unless all succeeded | 5 min |
| `e2e.yml` (pull requests into main, pushes to main, on demand) | `e2e (shard N/4)` | `make e2e-shard SHARD=N`: `playwright test --shard=N/4`, with its own API, launcher, Vite server and save folder | 45 min |
| | **`e2e`** | needs the four shards; fails unless all succeeded | 5 min |
| `determinism.yml` | `digests (...)`, `compare` | unchanged | |
| `nightly.yml` (nightly, on demand; M59b) | `changed` | M71r-B: a scheduled nightly runs only if `main`'s head differs from the head of the last nightly that ran (`tools/ci_gate.py nightly`); otherwise `nightly (neutral)` cancels the run, never green | 5 min |
| | `nightly (balance)` | `make balance`, alone | 180 min |
| | `nightly (nightly-ci SHARD=N)`, N = 1-10 | `make nightly-ci SHARD=N`: the shard's pooled tests one at a time (`-n 0`), then its single-core tests (`-n auto --dist loadfile`) | 180 min |
| | `durations (check N/4)`, `durations (e2e N/4)`, `durations` | the `check` tests and Playwright files measured on CI, merged into the `durations` artifact | 45, 60, 10 min |
| `weekly.yml` (Sundays, on demand; M59b) | `weekly (X)` | `make X`, one long target a job | 360 min |
| | `weekly play (S K/2)` | `make weekly-play`: half of a long v4 or M43 shard's runs, saved as an artifact | 360 min |
| | `weekly (S)` (the judge) | `make S` on the two halves' runs (`TST_V4_LOAD` / `TST_V5_LOAD`) | 360 min |
| `timing-saves.yml` (on demand) | `timing save (2069)`, `timing save (2100)` | `make timing-save-N`: rebuilds one late v6 save under `check.yml`'s key (M60; M71r-B: no longer on every push) | 180 min |
| `tag-milestone.yml`, `release.yml` | `tag` | M71r-B: tag a merge commit only when `check`, `e2e` and `compare` each succeeded on the first attempt of a push run to `main` of this repository, on that exact commit (`tools/ci_gate.py commit`) | |

The rulesets require the summary jobs: `check` ("Main protection") and `e2e` ("Main"), so adding
or removing a shard never changes a required name. `tag-milestone` runs when any of `check`, `e2e`
and `determinism` completes on `main`; the last to finish tags (review 12 ruling 9). A re-run, a
pull-request run, a fork's run or a run on another commit never counts, so a check made green by
re-running can't produce a milestone or a release tag.

**`uv` is pinned** (`version:` on every `setup-uv` step; M77). Without a version the action asks
GitHub's API for the latest release in every job, and one dropped connection turns a required check
red before a test has run. To upgrade, change the version in every workflow in one pull request.

## The shards

- **Backend:** `tests/conftest.py`'s `--shard K/N` sorts the collected tests (after the `-m`
  filter) heaviest first by `backend/tests/durations.json` and gives each to the lightest shard,
  weighing each test at its duration plus 1.3 s. A test missing from the file counts as the mean.
- **Playwright:** `frontend/e2e/shard-reporter.ts` takes `--shard=N/T` over from Playwright
  (whose own split, by test count in file-name order, put the M31-M55 flows together at 1.99x the
  mean): whole spec files, heaviest first by `frontend/e2e/durations.json` (seconds a file), to
  the lightest shard. Tests within a file, and files within a shard, keep their order.

## The fixture cache

The e2e flows build their saves with `tools/e2e_*_save.py`, each through `tools/e2e_cache.py`.
In CI (`TST_E2E_FIXTURE_CACHE`, kept by `actions/cache` a shard) a call that builds a new save is
restored from the cache, its name written back and its output replayed, or built and stored.
Calls that edit an existing save run as before. The key is a hash of `backend/tst/**`,
`backend/data/**`, `backend/migrations/**`, `tools/e2e_*`, `backend/uv.lock` and
`frontend/e2e/durations.json`; inside it each save is keyed by its tool and arguments. The engine
is deterministic (ADR-0002); `backend/tests/integration/test_e2e_cache.py` holds a cached save's
state digest and ledger to a fresh build's. A change to the spec files alone keeps the cache: a
save a new argument asks for is built (and not stored until the key changes).

## The late v6 saves (M60)

`check (timing)` times a January 2069 month of M37's dynasty game whose player also runs the v6
industries, and a December 2100 month of M52's sandbox continuation
(`backend/tests/integration/test_m60_perf.py`: the median and the worst month under 1,000 ms runner-adjusted, Reece's rule since M60). Each save takes
about an hour to build, longer than the job's limit, so the job never builds them:

- the saves are cached under `timing-save-N-<hash>`, the hash of `backend/tst`, `backend/data`,
  `backend/migrations`, `backend/uv.lock` and the three save tools (M71r-B), so a save is built by
  the engine it times. Each job hashes them once, in a step right after the checkout and
  excluding `__pycache__`, and every cache step uses that output: a key hashed again after the
  build saw the `.pyc` files Python wrote and named a cache nothing looked up (CI run 50559224686);
- `check.yml`'s `timing save (N)` jobs look the key up; on a miss (a pull request that changes the
  engine or data, or an evicted cache) they build the save, about an hour, and cache it;
- `check (timing)` restores exactly those keys into `/tmp/tst-timing` and fails if one is missing
  (`fail-on-cache-miss`); with `TST_REQUIRE_TIMING_SAVES=1` a guard without its save fails instead
  of skipping (`test_m60_perf.save_path`). Locally a missing save still skips.

Before M71r-B the job restored the newest save its branch could read and skipped a guard without
one, so `check (timing)` could go green timing nothing, or time a save an older engine built (review
12 R12-46).

`timing-save-2100` builds with `tools/m52_save.py --save-only` (M60c): the save is judged only
on reaching December 2100 without an error or overflow, and M52's economy target (M67's) is
printed as a note, so a balance miss no longer leaves `check (timing)` without its save.

**Runner adjustment (M60c).** Each guard divides its wall times by the runner's ratio: the median of
every calibration sample taken around the timed save (`tests/calibration.py`, `SAMPLES` = 9 before
the first run and after each run, so 36 for M60's three runs) over `REFERENCE_S` (89 ms). The workload
is a frozen-dataclass copy-and-sort pass and an in-memory SQLite pass in the 2:1 mix that tracks a
late month best across the fleet's CPU types (a month over the workload varied 2.4% between 24
runners of six CPU types, 4.8% with the old dict-and-Fraction workload). The report prints the ratio, the sample count and the
interquartile range.

A save built a few commits back is still a 2069 or 2100 world: migrations bring it up to date and
the engine plays it on. Locally, `make timing-saves` builds both into `TIMING_SAVE_DIR`
(`/tmp/tst-timing`), and `make check-timing` uses them from then on.

## The nightly's shards (M59b)

Most nightly tests start a process pool of `os.cpu_count()` workers (`TST_BALANCE_JOBS`). Under
`-n auto` four of them shared the 4-vCPU runner (sixteen processes on four cores), so a test took
three to four times as long as alone: `test_balance_targets` 100-127 minutes inside a shard against
28-55 for `make balance`, the same runs alone, and shards 1, 5 and 6 reached the 180-minute limit.

`backend/tests/nightly_shards.py` splits the `nightly` tests into `NIGHTLY_SHARDS` (Makefile, 10)
shards of two parts each, which `tools/nightly_shard.py` runs one after the other:

- **pooled**: the tests whose CPU seconds are at least 1.5x their wall seconds, one at a time
  (`-n 0`), each with the whole runner for its pool;
- **serial**: the single-core tests, `-n auto --dist loadfile`.

Each test's seconds and CPU seconds come from `backend/tests/nightly_times.json`, which the nightly
measures as it runs (`--times-out`; the `durations` artifact's `backend/tests/nightly_times.json`).
A test missing from it counts as pooled at the mean. Tests sharing a class-, module- or
package-scoped fixture, or a module-level cache named in `TOGETHER`, stay on one shard, so a
cache is built once, as when they were measured. Groups go heaviest first to the shard whose
predicted time grows least: pooled seconds add up, the serial part takes its seconds over four
workers or its heaviest file, whichever is longer.

## The weekly's long shards (M59b)

The v4 shards (`weekly-v4-a`, `-b`, `-c`: ten seeds each) and M43's 30-year v5 shards
(`weekly-m43-a1` to `-c2`: five each) took up to 306 of their 360 minutes. Each now plays its runs
in two `play` jobs (`make weekly-play MODULE=v4 SEEDS=1-10 PART=1/2`, `tools/weekly_play.py`:
every second run of the shard's plan, saved with `v4.save` / `v5.save`) and a judge job, named as
the shard's job was, runs the shard's own target on the two halves: the Makefile's `PLAYED` passes
the saved files as `TST_V4_LOAD` / `TST_V5_LOAD`, and the test judges exactly the shard's runs (it
fails, naming them, if a run is missing or doubled). The engine is deterministic (ADR-0002), so a
run played in another job is the run the test would have played. Locally, with no saved halves,
`make weekly-v4-a` plays its runs itself as before; so does a shard named in a dispatch's `parts`
input (the play and judge jobs run only on a full weekly).

**Judged on 30 seeds** (Reece, 2026-12-28): V4.T1, V5.T1 and I3 are judged once, on seeds 1-30
together, by `weekly (weekly-pooled)` (`make weekly-pooled`, `tests/balance/test_pooled_balance.py`)
on every `play` job's saved runs; the shards and `weekly-v3-integration` print them without a
verdict. It plays nothing, and fails if a run is missing. I3 reads v4's runs, which play the same
games as v3's. M34's target 4 is judged on seeds 1-30 inside `weekly-v4-systems`.

## The guard

`backend/tests/unit/test_ci_shards.py` predicts each shard's job minutes from the durations files
and the workflows' matrix sizes and limits:

- check: 1.7 minutes plus the shard's other work, plus `CHECK_FACTOR` (28.3 / 66.2) x its weighted
  minutes. A test's weight is its duration plus `SHARD_OVERHEAD_S`, times its `POOLED_CHECK` factor
  (`tests/conftest.py`, M71r-B): a test that starts a process pool (M48's `m48.run(jobs=4)`) runs
  about 3.5 times as long on a 2-core runner as its 4-core duration says, so the split and the guard
  both weigh it so (fitted on 29 CI runs: shard 1, which held it, ran 21-28 minutes when the others
  ran 12-19);
- check, as measured (M71r-B): `backend/tests/check_shard_minutes.json` holds each shard's real
  minutes from the last ten complete `check.yml` runs (`tools/ci_measure.py --check-out
  backend/tests/check_shard_minutes.json --check-runs 10`); once at least five runs of the current
  split are recorded, the slowest of them is judged against the limit as the prediction is;
- e2e: 3.2 minutes plus the shard's summed file times;
- nightly (M59b): 3 minutes plus the shard's predicted seconds (`nightly_shards.plan`), from the
  Makefile's `NIGHTLY_SHARDS` and `nightly.yml`'s limit; a nightly test without a measured time is
  a warning;
- weekly (M59b): each job's slowest recent minutes from `backend/tests/weekly_times.json`
  (`tools/ci_measure.py --weekly-out`); a job without a time is a warning.

Over 70% of the limit the slowest shard is a warning (the GitHub job summary and a pytest
warning); over 90% the test fails. A spec file without a measured time is a warning.

## Rebalancing

When the guard warns:

1. **Backend:** run `make test-durations` (the whole suite, `-n auto`, on a 4-core machine) and
   commit `backend/tests/durations.json`. The nightly also uploads a CI-measured file (artifact
   `durations`, `backend/tests/durations.json`, from `tools/ci_durations.py`); CI's 2-core times
   are on another scale from local ones, so if you commit that one, refit `CHECK_FACTOR` in the
   guard (CI pytest minutes / predicted weighted minutes).
2. **Playwright:** take `frontend/e2e/durations.json` from the latest nightly's `durations`
   artifact (every file measured on CI with no fixture cache) and commit it.
3. **Nightly:** take `backend/tests/nightly_times.json` from the latest nightly's `durations`
   artifact and commit it; a test's time varies up to 1.7x between runs, so with two recent runs
   keep each test's slower reading (M59b's close-out did). **Weekly:** `python tools/ci_measure.py --runs 1 --weekly-out
   backend/tests/weekly_times.json` after a full weekly (read only runs since the weekly's jobs
   last changed) and commit it.
4. If a balanced shard is still over 70%, add a shard: the matrix in the workflow, `check-ci-N`
   (or `E2E_SHARDS`, or `NIGHTLY_SHARDS` with nightly.yml's `nightly-ci SHARD=N` entries) in the
   Makefile, the `--shard N/M` in each `check-ci-N`, and its `.PHONY` entry;
   `tests/unit/test_m71r_b_timing_and_shards.py` fails until the workflow's matrix, its job name and
   the Makefile agree. The summary job keeps the required check's
   name, so no ruleset change is needed. A weekly job over 70% splits as the v4 shards do (more
   `play` parts, or a new played shard).

To read every nightly and weekly test's CI time from the last runs: `python tools/ci_measure.py
--runs 5` (the `gh` CLI; M59b sub-task 1).

Never lengthen a limit, skip or retry a test to make a shard fit (CLAUDE.md section 8).
