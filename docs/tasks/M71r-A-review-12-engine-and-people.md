# M71r-A: Review 12's engine, hidden-value and people fixes (lane C)

**Goal:** the hidden-value harness can fail on any leak. Every acquisition goes through one valuation with the net-cash floor. Negotiated terms are what's applied. People, poaching and talks behave as the playtest expected. `main`'s nightly is green, or every red row is bounded.

**Findings:** `docs/reviews/review-12-consolidated.md` items **1, 2, 4–12 and 32** · **Rulings:** 1–6, 8 · **Depends on:** `m70-done` · **Lane:** C, alongside M71, M72 and M71r-B

## Authority

Items 1 and 2 are P1s, already reported and ruled: **fix them; don't stop for them.** Stop only for a new P1.

## Lane

- Its own session, in its **own clone or worktree**, on its own branch from `main`.
- CLAUDE.md §9's decision rules apply. Never widen a band or bound; never re-run a failed check to get green.
- Every playtest bug fixed here first gets a test that reproduces it (ruling 8).
- **No fixed merge order:** the first ready merges first; the others merge `main` and re-run their guards.
- Branch: `m71r-a`.
- **Owns:**
  - `tests/hidden/` (the harness);
  - `tst/sim/people/`, `tst/sim/negotiation/`, `tst/sim/talks/`;
  - `tst/sim/mna/`, `tst/sim/group/`, `tst/sim/founder/shares.py`, `tst/sim/world/groups.py`'s purchases;
  - `tst/sim/hiring/`'s recruiter cost, `tst/sim/finance/statements.py`'s non-operating list;
  - `tst/balance/` (scripts and `known_misses.py`), `balance.yaml`'s people, talks and M&A keys.
- **Must not edit:** M71's interface and notification files, M72's history data, or M71r-B's workflows and guard tests.

## Sub-tasks (commit after each)

1. **The harness can fail** (item 4, ruling 2):
   - large steps, varied before the month plays;
   - every marked field planted, and the unmarked hidden fields marked;
   - every save GET route reached, failing on an unfilled parameter, with query strings;
   - action refusals, inbox items, prompts and the CLI compared;
   - one planted-leak test per surface.

   Fix every leak it then finds, item 1 first (ruling 4).
2. **One valuation path** (item 2, ruling 3): every acquisition and exit through one function with the net-cash floor; net cash includes banks' reserves, securities and investments. **Tests:** A02's three reproductions, and a property test that no acquisition creates cash.
3. **Holdings and money** (item 12, ruling 5):
   - bargain gains non-operating;
   - stakes paid on upgraded saves;
   - world purchases and buy-outs settle stakes and founder holdings;
   - payouts capped at price;
   - brands and stakes re-parented on integration;
   - equity-method floor at 0.
4. **Terms applied and talks honest** (items 6–10):
   - an agreed offtake pays the agreed price;
   - an allied acquisition opens its deal;
   - rivals' poach offers sit above the target's pay by their appetite;
   - "Poach from" picks people by role, not the CEO into an engineer seat, and shows the rival's offer in the counter;
   - one-to-ones vary by person and say who's speaking;
   - a broken promise reports the promise made;
   - Promote proposes a raise;
   - overdue contracts raise the leaving chance;
   - the emergency recruiter's fee scales with salary, not cash.
5. **Scripts and balance** (items 5, 11, 32, rulings 1 and 6):
   - the tutorial script uses only shown values;
   - mentoring keys sit inside the attribute range;
   - each sensible-player change justified as play or reverted;
   - M10 T2, M13b.T5 and M27 40.10 T1 met by game tuning, or bounded rows owned by M71r-A;
   - known-miss bounds no wider than readings.

   Then a full nightly and weekly, green or bounded.
6. **Close-out:**
   - re-play Playtest 7's cards 4, 5 and 11 through the interface;
   - fill in the Resolution column for lane C's items;
   - CHANGELOG;
   - merge with `Milestone-Tag: m71r-a-done` and confirm the tag.

## Acceptance criteria

- [ ] The harness fails on a planted leak on every surface, and is green.
- [ ] No acquisition or exit creates cash (property test).
- [ ] Every playtest bug in items 6–10 has a reproducing test that now passes.
- [ ] `main`'s next nightly green, or every red row bounded and owned.
- [ ] `make check`, `make check-timing`, `determinism` and CI `e2e` green on the first attempt; merged with `Milestone-Tag: m71r-a-done`.

## Decisions made

## Follow-ups
