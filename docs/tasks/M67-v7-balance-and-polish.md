# M67: v7 balance and polish (closes v7)

**Goal:** close v7. Every known miss is met or carried to v8 with a reading and a reason. The nightly is green on `main`. Deeper rivals (M62) and people (M63) are balanced against every strategy. v7.0.0 ships.

**Inputs:**
- `backend/tst/balance/known_misses.py`: 26 rows, all owned by M67 (V1, V2.wins, V3.ai, V3.margin, V4.T1.1, V4.T1.3, V4.T4, V5.T1.ev_integrator, V5.T1.space_and_defence, I1, M13b.T1, M13b.stage3, M13b.T5, M17.T5, M19.T1, M21.T3, M22.T2.variant, M31.T3, M46.listed_capital, M50.T2.rounds, M50.T2.failures, M51.T2.hard_rivals, M51.T2.no_acquisitions, M51.T2.no_automation, M52.economy_2100, M54.T5);
- `main`'s nightly: `test_m51_balance.py::test_63_4_targets_1_and_2` failing (run after `m67r-a-done`);
- M67r-A's decisions 18 and 20 (seed-luck notes and the readings moved by the stable stream keys and sim-core 0.6's exact generator);
- review 11 rulings 7 and 8;
- every v7 brief's "Follow-ups";
- playtest notes, if Reece adds any.

**Depends on:** `m67r-a-done`, `m67r-b-done`, `m59b-done` · **Lane:** single, alongside M66 (front end only); merges last.

## Rules

- **Never widen a band or a bound to pass** (Reece, 2026-11-28). If a band is wrong, show why with evidence and **stop and ask**.
- CLAUDE.md §9's rules apply. Rule 2's first step (a script lacking a sensible player's behaviour) comes before tuning the game, above all for scripts that predate M62's rivals and M63's people: a sensible player now keeps promises, mentors and answers price wars.
- **No re-runs to green** (review 11 ruling 5).
- History to 2025 holds (M28's fingerprint, M43a's bands, M50b's 2000–2009 fingerprint).

## Lane

- Its own session, in its **own clone or worktree**, on branch `m67-balance` from `main`.
- **Owns:** `backend/data/balance.yaml` and the data files' tunable keys, `tst/balance/**`, `known_misses.py`, `docs/balance-targets.md`, the v7 status in `docs/roadmap.md`, and the v7.0.0 release notes.
- **Must not edit** `frontend/` (M66's).

## Sub-tasks (commit after each)

1. **Readings:** the nightly and weekly on the branch, with one table of every target: reading, band and seeds (1–10 and 11–40). Separate seed luck (rule 4) from real misses.
2. **Scripts first:** bring the strategy scripts up to v7's sensible player:
   - keep promises and use mentoring (M63);
   - answer a price war, and avoid hostile moves against allies (M62);
   - use contract talks.

   Record each script change and the readings it moved.
3. **Strategy balance:** V1, V2.wins, V3, V4 and V5 (dominance and the under-performers), and I1. Print the field before and after.
4. **System targets:** M13b, M17, M19, M21, M22, M31.T3, M46's listed capital, M50.T2 (ruling 7: unmeasurable fails; re-measure on seeds 1–30, and if still unmeasurable, stop and ask), M51.T2 and its nightly failure, M52's 2100 economy, M54.T5.
5. **v7's own targets on the combined code:** M62's §67.8 and M63's §68.9 still hold after tuning; the tutorial chapters still complete (M65's guard).
6. **Every row closed or carried:** met (row removed), or re-owned to `v8` with a numeric reading and a one-line reason. No row stays owned by M67.
7. **Close-out:**
   - one last full nightly and weekly on the branch, green, with the table;
   - **v7 status** in `docs/roadmap.md`;
   - CHANGELOG;
   - merge with `Milestone-Tag: m67-done` and confirm the tag;
   - once M66 has merged, add a player-facing `## v7.0.0` section to the CHANGELOG (bullets: rivals with strategies and memory, people with ambitions, promises, mentoring and contract talks, the tutorial campaign and three ways to start, the new navigation and search, sim-core's platform-exact randomness, review fixes) through a docs pull request;
   - dispatch `release.yml` with version `7.0.0` from `main`. Confirm the release, its installer and its checksum, and report.

## Acceptance criteria

- [ ] `main`'s nightly and weekly green after the merge, with no band or bound widened.
- [ ] `known_misses.py` holds only rows owned by `v8`, each with a reading and a reason.
- [ ] History holds; M62's, M63's and M65's targets hold.
- [ ] `make check`, `make check-timing`, `determinism` and CI `e2e` green on the first attempt; merged with `Milestone-Tag: m67-done`; v7.0.0 published from `main` after M66.

## Decisions made

(filled in by the session)

## Follow-ups

(filled in by the session)
