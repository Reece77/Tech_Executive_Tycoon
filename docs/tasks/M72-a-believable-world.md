# M72: A believable world (v8, lane B)

**Goal:** every start year (1995, 2000, 2008, 2010) opens on the world as it was. Companies exist only from their founding, at their real size. The dot-com bust bites. Wages and rivals change over the decades as they did. Negative turns work everywhere. This is playtest 7's second-ranked direction for v8.

**Findings:** `docs/reviews/review-12-consolidated.md` items **21–25** · **Rulings:** 7, 8 · **Depends on:** `m70-done` · **Lane:** B, alongside M71, M71r-A and M71r-B

## Lane

- Its own session, in its **own clone or worktree**, on its own branch from `main`.
- CLAUDE.md §9's decision rules apply. Never widen a band or bound; never re-run a failed check to get green.
- Every playtest bug fixed here first gets a test that reproduces it (ruling 8).
- **No fixed merge order:** the first ready merges first; the others merge `main` and re-run their guards.
- Branch: `m72-world`.
- **Owns:**
  - incumbents' and investors' founding dates and sizes by year (`incumbents.yaml`, `investors.yaml` and their dossiers);
  - entrants (`entrants.yaml`, keyed by name: B14);
  - the capital-markets history (venture appetite and valuations, 1995–2003);
  - wage history (market rates by role and year);
  - the negative-turn fixes in medical, pharma, products and power;
  - `tst/balance/m50c.py`'s tests;
  - the `determinism` job's digest list.
- **Must not edit:** M71's interface files, or M71r-A's people, M&A and harness files.
- Shared: `balance.yaml`, ADR-0013, CHANGELOG (keep both sides).

## Sub-tasks (commit after each)

1. **Who exists when** (item 21, ruling 7):
   - every incumbent has a founding date (sourced), and from 1995 it exists at its start-year size (revenue, staff, cash), or arrives at founding as an entrant;
   - investors likewise;
   - a test lists every company visible in 1995, 2000, 2008 and 2010, and checks each against its founding date and size band.
2. **The bust bites** (item 22): venture appetite, valuations and IPO windows from the dossier. **Test:** the 2000 start's August 2001 offer rate on a 2k-ARR company falls to at most 1 in 4 firms (P12's reproduction), and M50b's bust target holds.
3. **Wages and the long run** (item 23):
   - market rates by role move with history to 2025, then with the economy;
   - incumbents' headcount follows revenue (no SAP with 2 staff in 2026);
   - rivals' leadership in late years makes sense.

   Record readings for 2010, 2019 and 2031.
4. **Negative turns** (item 24):
   - `int | None` for "never" (A15, A37);
   - products' expected features before 2010;
   - the Power screen's month label;
   - stream packing for negative turns made unambiguous in TST's keys (and raised on sim-core for 0.7), with a collision test;
   - entrants keyed by name.
5. **Guards for early starts** (item 25):
   - a nightly test for M50c's §60.8–§60.11 targets, with known-miss rows if any miss;
   - the `determinism` job adds a 1995 and a 2000 start (to 2003) and one month past 2030.
6. **Close-out:**
   - re-play Playtest 7's cards 6 and 7 (2000, 1995, and Cash out) through the interface;
   - re-record fixtures with reasons;
   - CHANGELOG;
   - merge with `Milestone-Tag: m72-done` and confirm the tag.

## Acceptance criteria

- [ ] No company or investor appears before its founding, in any start year; sizes within band.
- [ ] The bust bites on the 2000 and 1995 starts; M50b's and M50c's targets tested nightly.
- [ ] Negative turns correct in every system named.
- [ ] `make check`, `make check-timing`, `determinism` and CI `e2e` green on the first attempt; merged with `Milestone-Tag: m72-done`.

## Decisions made

## Follow-ups
