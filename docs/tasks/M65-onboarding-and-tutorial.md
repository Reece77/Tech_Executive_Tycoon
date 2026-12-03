# M65: Onboarding and the tutorial campaign (v7, lane B)

**Goal:** a new player learns the game by playing it. There are three ways in: a **tutorial campaign**, a **guided standard game** (M29's guidance brought up to date with v4–v6), and **expert** (no help). Each system explains itself the first time it unlocks.

**Builds on:** M29 (formulas §42: progressive unlocking, the guided first year, What next), M51's scenarios and goals (§63), M64's navigation, components and search (`docs/ui/`) · **Depends on:** `m64-done` · **Lane:** B, alongside M62, M63 and M59b

## Design (defaults from the v7 outline)

1. **The new-game screen** offers Tutorial, Guided and Expert, plus the existing start years, scenarios and custom scenarios.
2. **The tutorial campaign:** five chapters, each an M51-style scenario with a goal, a deadline and a short coach. Coaching is written text from templates, never the LLM. Chapters:
   1. **Found and ship** (2010): name the company, hire two people with interviews, ship a first product, reach 100 customers;
   2. **Grow to a Series A:** set prices and marketing, raise a seed, reach the A's ARR gate;
   3. **Your first rival war:** a scripted rival undercuts you; respond with price, features or a niche;
   4. **Scale to an IPO:** a second region, a COO, the board, the IPO;
   5. **A conglomerate's first acquisition:** buy and integrate a company, using M47's negotiation.

   Each chapter starts from a prepared save, so it can be played alone. Completing one unlocks the next and its own achievements (a tutorial set, outside M25's).
3. **Guided standard game:** M29's guided first year extended. **First-unlock cards** for every system from v3 to v6 (fabs, power, platforms, regulation, telecom, banks, media, conversations, currencies, family): one screen each, saying what it is, why it matters now and the first sensible step, with a link to its Guide entry and Explain. Shown once, and replayable from Guides.
4. **What next** (M29) covers every system, with suggestions drawn from the player's state, not LLM text.
5. **Expert:** no cards and no coach; Guides and Explain stay available.
6. **The History crash** found by M64's audit (`tst/api/history_views.py:324`, an empty `salary_cents` on a job offer in a long game) is fixed here as sub-task 0, with a test of that save's shape.

## Lane

- Its own session, in its **own clone or worktree**, on branch `m65-onboarding` from `main`.
- **Owns:**
  - the new-game screen;
  - `tst/sim/modes/tutorial.py` and the tutorial chapters' data (`tutorial.yaml`);
  - the prepared chapter saves' builder (`tools/tutorial_saves.py`);
  - the first-unlock cards (`frontend/src/screens/onboarding/`, the guides data);
  - What next's rules;
  - `tst/api/history_views.py` (the one fix).
- **Must not edit** M62's or M63's engine files. The tutorial's scripted rival uses existing rival levers, or M62's strategies once it merges.
- CLAUDE.md §9's decision rules apply.

## Sub-tasks (commit after each)

0. **History's crash fix** with its test.
1. **The new-game screen** with the three ways in, on M64's `PageLayout`.
2. **First-unlock cards** for every system, and What next's rules for v3–v6.
3. **The tutorial campaign:** five chapters with goals, coaching and prepared saves; a tutorial achievement set. Each chapter is tuned so a sensible script completes it on at least 9 of 10 seeds within its deadline, and a passive one fails.
4. **Guided and Expert** settings, changeable in Settings during a game.
5. **Close-out:**
   - **Playwright:** chapter 1 played from start to finish through the interface; a first-unlock card for telecom;
   - CHANGELOG, README index row;
   - merge with `Milestone-Tag: m65-done` and confirm the tag.

## Acceptance criteria

- [ ] History's timeline loads on the long save.
- [ ] All five chapters completable (the sensible script, 9 of 10 seeds each) and playable from their own saves.
- [ ] A first-unlock card exists for every system that unlocks.
- [ ] A normal game, a scenario and a custom game are unchanged (state cache, golden snapshots).
- [ ] `make check` and CI `e2e` green; merged with `Milestone-Tag: m65-done`.

## Decisions made

(filled in by the session)

## Follow-ups

(filled in by the session)
