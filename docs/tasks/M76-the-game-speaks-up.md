# M76: The game speaks up (v8 round 4, lane A)

**Goal:** what matters reaches the player, and routine noise doesn't. Delegates hand over instead of vanishing, automation never stops silently, and the stop rules weigh a company's health above single events. This is playtest 8's first-ranked item.

**Evidence:** `docs/playtests/playtest-8-claude.md`, card 13 and "the short version": all five delegates resigned in a 15-year campaign; automation stopped; staff fell from 41 to 18 with nothing said; meanwhile six Critical-only stops were for single resignations. Also the missing launch-ready notice.

**Builds on:** M27a's automation and delegates (formulas §40), M71's stop rules and alerts (`tst/sim/alerts.py`), What next (`tst/sim/whatnext.py`), M63's people (§68), M70's talent pool.

**Depends on:** `m73-done` · **Lane:** A, alongside M77 (B) and M78 (C); M75 may run beside them.

## Design (defaults; write formulas §70 from this as sub-task 1)

1. **Deputies:** each delegated area can name a **deputy**: the player picks one, or the area's delegate proposes one from the team. When a delegate leaves, the deputy steps up at once on the same money limit and rules, and the player is told in one line ("Priya Shah now runs Hiring; she was Marcus Lee's deputy"). With no deputy, the area falls back to the CEO and **Needs you** says so the same month.
2. **Automation never stops silently.** Any area that loses its owner, its budget or its rules is a **Needs you** item until it is reassigned or switched off on purpose. The monthly digest opens with a line per area that ran with no owner.
3. **Stop rules weigh health over events.** Until needed and Holiday stop for:
   - a delegate leaving with no deputy;
   - two or more key people (senior and above) leaving in a quarter;
   - headcount falling by 15% or more over six months;
   - an area of automation without an owner;
   - and M71's existing rules.

   A single junior or mid-level resignation no longer stops the game; it goes in the digest. Event filler (playtest 8's follow-up) is varied from the template library: no template repeats within 24 months in a save.
4. **Launch-ready notice:** when a product's launch gates are all met, it is a What next item, and a one-line inbox notice the first time.
5. **Departing delegates warn first:** a delegate's falling morale shows on the Automation screen, as on the People screen, and an at-risk delegate (low morale, an approach by a rival) is a What next item.
6. **Stream:** `succession` (82): `(0, company id, area, month)`, a delegate's proposal of a deputy when the player hasn't named one.

## Lane

- Its own session, in its **own clone or worktree**, on branch `m76-speak-up` from `main`.
- **Owns:**
  - `tst/sim/automation/` (owners, deputies, the digest);
  - `tst/sim/alerts.py`, `tst/sim/whatnext.py`;
  - the event template library's repetition rule;
  - the Automation screen, the digest view, the inbox and Needs you;
  - formulas §70, `tst/balance/m76.py`.
- **Must not edit:** M77's board and contract files, or M78's industry entry files.
- CLAUDE.md §9's rules apply; no re-runs to green. Each playtest-8 symptom gets a reproducing test first (review 12 ruling 8).

## Sub-tasks (commit after each)

1. **Formulas §70,** the `succession.*` keys, stream `succession`, migration, data dictionary.
2. **Deputies and succession.**
3. **Automation never silent:** Needs you, and the digest lines.
4. **Stop rules re-weighted,** and filler varied.
5. **Launch-ready and at-risk-delegate notices.**
6. **Targets** (formulas §70.6, printed):
   - **nothing dies silently:** in a 15-year Holiday campaign on seeds 1–10, every area left without an owner reaches Needs you within a month;
   - **stops matter:** in the same runs, at least 80% of stops are for the health rules or a decision, not a single routine resignation;
   - **succession works:** with deputies named, no area runs ownerless for more than a month;
   - **turn time** under 1,000 ms a month;
   - every earlier guard holds.
7. **Close-out:**
   - **Playwright:** name a deputy, then the delegate resigns and the deputy steps up; a 5-year Holiday stops for a falling headcount;
   - re-play playtest 8's card 13 (the long run) through the interface;
   - CHANGELOG;
   - merge with `Milestone-Tag: m76-done` and confirm the tag.

## Acceptance criteria

- [ ] Playtest 8's long-run failure reproduced in a test, then fixed.
- [ ] §70.6's targets printed and met.
- [ ] `make check`, `make check-timing`, `determinism` and CI `e2e` green on the first attempt; merged with `Milestone-Tag: m76-done`.

## Decisions made

## Follow-ups
