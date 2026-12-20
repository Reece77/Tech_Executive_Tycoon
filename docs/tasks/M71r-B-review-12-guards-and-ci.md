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

## Follow-ups
