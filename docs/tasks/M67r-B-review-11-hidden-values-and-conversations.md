# M67r-B: Review 11's hidden values, conversations and guards (lane B)

**Goal:** end the hidden-value leaks for good, with one generic harness that checks every route, inbox item and prompt against every hidden field. Close review 11's conversation, tutorial and balance-guard items. **No new features.**

**Findings:** `docs/reviews/review-11-consolidated.md` items **1–7, 8 (`contracts.py` and `deals.py`), 9, 15 (API and engine), 16–19, 22, 23, 27, 30, 31, 34, 38 (after Reece's answer) and 39 (the CLI)** · **Rulings:** 1, 2, 3, 6, 7, 8 · **Depends on:** `m62-done`, `m63-done`, `m65-done` · **Lane:** B, alongside M67r-A, M66 and M59b

## Authority

These P1s (items 1–6, 8 and 9) are reported and ruled: **fix them; don't stop for them.** Every fix here strengthens CLAUDE.md §8's guarantee. Stop only for a new P1 the reviews didn't name.

## Lane

- Its own session, in its **own clone or worktree**, on branch `m67r-b` from `main`.
- **Owns:**
  - `tst/sim/people/`, `tst/sim/negotiation/`, `tst/sim/talks/`, `tst/sim/media/actions.py`;
  - `tst/conversations/`, `tst/api/` (except M67r-A's item 29 views), `tst/events/service.py`, `tst/cli.py`;
  - `tst/sim/modes/tutorial.py`, `data/tutorial.yaml`, `tst/sim/modes/world.py`'s tutorial start;
  - `known_misses.py`, `tests/balance/`, the hidden-value tests and harness;
  - the `CHANGELOG` correction (item 27).
- **Must not edit** M67r-A's files (see its brief), M66's front end, or M59b's workflows.
- **Item 15's button** is M66's; this lane provides the API.
- CLAUDE.md §9's decision rules apply.

## Sub-tasks (commit after each)

1. **The generic harness first** (ruling 1, item 22):
   - every hidden field marked with `hidden_field()`;
   - the harness derives its arms from `hidden_names()` and runs on a played late save (with rivals' strategies, people's ambitions and loyalty, chemistry, relation scores, a pending untold approach and a media lead);
   - for each field it varies the value, plays a month, then compares byte for byte: every GET route, every action's refusal message, every inbox item and every prompt (template and mock modes).

   Commit it with the failing arms listed, then fix them.
2. **Hidden-value fixes** (items 1–7, ruling 2):
   - untold approaches filtered everywhere (`visible_moves` in intelligence, headlines and the CLI), with the stance event recorded only on disclosure;
   - the poaching offer, contract openings, ranges, Skip prices, previews and deal shifts from public projections;
   - Skip rounded to the shown step;
   - morale terms from label points, rounded, with ambition reasons under a neutral key (ruling 3; correct formulas §68.8);
   - the lead's fee from `offer_fee_cents` in the check, refusal and inbox;
   - one-to-one effects in words in the inbox and reasons.
3. **Exact money in contracts and deals** (item 8's part): rational reservation and counter floor, the offer band in integers, the `DEFERRED` row cleared.
4. **Stable key** for the told-or-not draw (item 9): `stream_key(rival.id, rival_key)`.
5. **Conversations** (items 15–18, 31, 38):
   - contract talks for hire and poach through the API (M66 wires the button);
   - the budget's reservation and charge in one transaction with the reservation's month, idempotent settlement, and the folder lock for `add_spend`;
   - Skip never fails (a refused Skip rolls back, stays open, and energy is checked at opening);
   - raise requests cleared by a satisfying raise, with the cooldown scoped to the deal key;
   - crash and race tests for `contract`;
   - the reply validator widened;
   - ruling 6 for expired contracts, as Reece answers it.
6. **Tutorial** (items 19, 30, 34):
   - chapter 3 names the undercut rival;
   - the hint is reworded, with one single-answer script per chapter;
   - chapter 5 requires an acquisition reached through the conversation;
   - funding histories match the ledger, and ARR is seeded at start;
   - an API-level test per chapter, asserting five.
7. **Balance guards** (item 23, rulings 7 and 8):
   - unmeasurable rows fail;
   - owners only from unmerged milestones, with every row numeric;
   - `M51.T2.hard_rivals` re-read and removed or re-owned;
   - rows for M46's listed capital and M31 T3;
   - a nightly `test_m62_balance.py` for §67.8, and exit codes for the target tools.

   Also correct item 27's CHANGELOG line and M61's decision 6.
8. **Close-out:**
   - the harness green;
   - re-record what moves, with reasons;
   - fill in the Resolution column for lane B's items;
   - CHANGELOG;
   - merge with `Milestone-Tag: m67r-b-done` and confirm the tag.

## Acceptance criteria

- [ ] The generic harness covers every hidden field and is green; a planted leak on any route makes it fail (a test of the harness).
- [ ] Every P1 here fixed with its reproduction as a test.
- [ ] Skip always available; the budget never loses or misdates a charge.
- [ ] `make check`, `make check-timing`, `determinism` and CI `e2e` green on the first attempt (ruling 5); merged with `Milestone-Tag: m67r-b-done`.

## Decisions made

(filled in by the session)

## Follow-ups

(filled in by the session)
