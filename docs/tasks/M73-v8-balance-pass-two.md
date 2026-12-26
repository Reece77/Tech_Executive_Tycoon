# M73: v8 balance pass two

**Goal:** retune what round 2 moved, and close as many of the 26 known misses as the game allows: the talent pipeline (M70), the stop rules and notifications (M71), the believable world (M72), and the people and valuation fixes (M71r-A). `main`'s nightly goes green, including M50's targets 2 and 3, red on the last full nightly (2026-12-22).

**Inputs:**
- `backend/tst/balance/known_misses.py`: 26 rows owned by `v8`:
  - V3.ai, I1, M22.T2.variant, V4.T2, V5.T1.ev_integrator, V5.T1.space_and_defence;
  - M50.T2.rounds, M50.T2.failures, M50b.T2.goal, M50c.T1.rivals_2000, M50c.T1.rivals_2008, M50c.T3;
  - M51.T2.no_acquisitions, M51.T2.no_automation, M51.T1.ev_maker;
  - M54.T5, M70.T2, M26.T2, M8.support, M11.T2, M24.T3, M10.T2, M10d.blitzscale, M13b.T5, E2.morale, M27.T1;
- M68, M70, M71r-A and M72's "Decisions made" and "Follow-ups";
- review 12's rulings 1 and 6;
- playtest notes from Reece, if he adds any.

**Depends on:** `m72-done` · **Lane:** A, alongside M74 (Claude's playtest of v7.2.0)

## Rules

- **Never widen a band or a bound to pass.** If a band is wrong, show why with evidence and **stop and ask**.
- **The game before the script** (review 12 ruling 6): a sensible-player change needs a reason a real player would give; otherwise tune the game.
- CLAUDE.md §9's rules apply; no re-runs to green.
- History holds (M28's fingerprint, M43a's bands, M50b's and M72's start-year checks).

## Lane

- Its own session, in its **own clone or worktree**, on branch `m73-balance` from `main`.
- **Owns:** `backend/data/balance.yaml` and data files' tunable keys, `tst/balance/**`, `known_misses.py`, `docs/balance-targets.md`.
- **Must not edit** the interface.

## Sub-tasks (commit after each)

1. **Readings:** the nightly and weekly on the branch, with one table of every row's reading, band and seeds (1–10 and 11–40), separating seed luck (rule 4) from real misses.
2. **M50's targets 2 and 3** (red on `main`), then the start-year rows (M50b, M50c), which M72's world moved.
3. **M70's own miss (T2: a weak scout's bias) and people rows** (E2.morale, M24.T3, M26.T2, M10d, M27.T1), now that mentoring, poaching and contracts work.
4. **Strategy rows** (V3, V4, V5, I1), and the rest by system.
5. **Every row closed or carried:** met (row removed), or kept with an updated numeric reading and a reason.
6. **Close-out:**
   - one last full nightly and weekly on the branch;
   - CHANGELOG;
   - merge with `Milestone-Tag: m73-done` and confirm the tag;
   - then confirm `main`'s next nightly is green.

## Acceptance criteria

- [ ] `main`'s nightly green after the merge, with no band or bound widened.
- [ ] At least half of the 26 rows closed; every remaining row with a current reading.
- [ ] `make check`, `make check-timing`, `determinism` and CI `e2e` green on the first attempt; merged with `Milestone-Tag: m73-done`.

## Decisions made

(filled in by the session)

## Follow-ups

(filled in by the session)
