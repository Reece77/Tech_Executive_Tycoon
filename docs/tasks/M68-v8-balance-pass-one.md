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

- [ ] V4.T1.1 and V5.T1.cloud_first green; at least half the 25 rows closed; every remaining row with a current reading.
- [ ] Mentoring and contract talks meet §68.9 for a sensible player on seeds 1–10.
- [ ] No band or bound widened; history holds.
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

## Follow-ups

(filled in by the session)
