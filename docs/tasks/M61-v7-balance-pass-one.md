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

(filled in by the session)

## Follow-ups

(filled in by the session)
