# ADR-0024: Start years before 2010

**Status:** accepted (2026-11-23, product manager, from Reece's v6 decisions of 2026-11-22) · **Milestone:** M50 · **Formulas:** §60

## Context

CLAUDE.md §7 fixes turn 0 at January 2010, and every system's data starts in 2010. v6 adds earlier start years (2008 first, then 2000 and 1995). A 2010 game, its golden snapshots and every guard must not change.

## Decision

1. **Turn 0 stays January 2010.** Earlier months are negative turns (January 2008 is −24). `tst.sim.calendar` converts both ways; nothing else does date arithmetic.
2. **Each save records its start turn** (0 for a 2010 game). Turn-indexed state and history tables accept negative turns; a migration widens nothing else.
3. **RNG streams accept negative turns** with the same derivation, so a 2010 game's draws are unchanged.
4. **Data series gain earlier entries** in the same files (years 2008 and 2009 first); the loader rejects a series that has a gap between the earliest start year offered and 2010.
5. **Start years are offered only when every system's data covers them:** 2010 always, 2008 from M50, and 2000 and 1995 when their milestones add the data.

## Consequences

- CLAUDE.md §7's "Turn 0 = January 2010" still holds; M50 adds a sentence about negative turns.
- Displays and the API show dates, never raw turns, so negative turns are invisible to the player.

## Amendment (M72, 2026-12-20): negative keys packed apart

Review 12 (R12-32) found that sim-core's packing of a negative turn, `NEGATIVE_TURN_BASE + |turn|` (two 32-bit words `[|turn|, 1]`), meets a key from 0: numpy packs a spawn key's parts into words with no length marker, so `stream(-t, X, *k)` drew what `stream(t, people_gen, *k)` drew whenever X's id was followed by people_gen's id (1). Decision 3 is amended:

- A spawn key whose turn or any key part is negative is packed by TST's factory (`tst.sim.rng.signed_part`): every part becomes `2**64 + 2|p| + (1 if p < 0)`, three words `[2|p| + sign, 0, 1]`. Its second word is 0; a key from 0 has a stream id (from 1) there, so the two can never meet, and every part has the same length, so two signed keys meet only when equal.
- A key from 0 at a turn from 0 keeps sim-core's derivation: a 2010 game draws exactly as before. Games that begin before 2010 draw differently from M72 on (their fixtures were re-recorded, CHANGELOG M72).
- `tests/unit/test_m56_streams.py` keeps sim-core's recorded corpus for every key from 0 and pins TST's draws for the signed keys; `tests/unit/test_m72_negative_turns.py` shows the old collision and that it is gone.
- A length-prefixed derivation that new starts opt into is raised for sim-core 0.7; when TST adopts it, this amendment's packing stays for saves made with it.
