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

1. **Chapters are scenario games.** A chapter is an M51 scenario keyed `tutorial/<key>` with goal kind `tutorial` (every step holds at once), defined in `backend/data/tutorial.yaml` (hashed with the game data, like `scenarios.yaml`), so a chapter save needs no schema change and its verdict, deadline and replay are M51's. Chapters never appear among the Scenarios screen's or New game's historical scenarios; a historical key with the prefix is refused.
2. **Chapter progress and the tutorial achievements** come from M51's app-wide results file: a chapter is completed when any save holds a success under its key; it opens the next; all five earn Graduate. The set stays outside M25's achievements (the brief), so nothing is written to the profile.
3. **Prepared saves:** each chapter's start (year, cash, staff, products, stage, and chapter 3's undercutting rival) is built by New game itself from `tutorial.yaml`, so every chapter is playable alone without shipping save files; `tools/tutorial_saves.py` builds the five saves through that path (and `--play` checks each with the script).
4. **Chapter 3's scripted rival** uses existing levers only (prices and quality on the rival's product at the start; `tst/sim/modes/tutorial.py`'s `apply_start`), not M62's strategies, which have not merged.
5. **The help level** (guided or expert) is UI state kept per save in `ui_settings.json` beside the saves, never in a save; a save without one is guided. Expert hides first-unlock cards, Getting started and the coach's line (the chapter's steps and verdict stay); Guides and Explain stay. A tutorial save shows the coach instead of Getting started.
6. **First-unlock cards** are UI text in `backend/data/unlock_cards.yaml` (validated at API start; not hashed; never read by the simulation): one per system that unlocks (`tst.sim.unlocks.SYSTEMS` not always open, 31) plus conversations. A card is shown only in a game whose player chose Guided (at New game or in Settings): a save made before M65 or by a tool keeps M29's guidance (Getting started, toasts) and shows no card until a level is set, because a card is a modal and an unasked-for one stands in front of whatever the player opened the save to do (M65's first CI run found it blocking seven earlier flows' fixture saves). In such a game a card shows for a system announced within the last **3 months** (`CARD_MONTHS`, so a save loaded a little after the unlock still shows it, and an old save does not show every card at once) and not yet seen; conversations' card after the first conversation. Seen cards are kept per save beside the saves.
7. **What next's v3-v6 lines** read only visible state, one line per system at most, after the briefing and automation lines (so the five-item cap keeps urgent items first): an open regulatory case (else a designation warning from the last 12 months, the cycle on which warnings repeat), a store removal, a fab waiting for its EUV tools, a grid outage last month at a live site with no power contract in its region, spectrum with no network in its region, foreign revenue at or above `fx.unlock_share` with no hedge, a chartered bank below its capital requirement, a title in development with no creative lead, and family strain (below `family.strain_below`) or an open succession. They link to the system's screen (link kind `screen`). No new tunables: thresholds are existing keys.
8. **The telecom card's e2e save** (`tools/e2e_m65_save.py`) is M53's telecom save with Telecom's announcement recorded in its month, as `tst.db.unlocks.announce` records a system the month its condition first holds; M53's builder writes the state without playing that month.
9. **Chapter tuning** (M65's own data; seeds 1-10, the sensible script against the passive one):

   | Chapter | Change | Before | After |
   | --- | --- | --- | --- |
   | found_and_ship | start cash | $400,000 (the sensible script went bankrupt in month 11) | $1,000,000 |
   | rival_war | the rival's undercut | 0.6 × the player's price | 0.5 × the price, quality at least 60 |
   | rival_war | the growth step | 1.5 × the start's customers | 1.6 × |
   | rival_war | deadline | December 2014 (the passive script also grew past the bar) | December 2013 |
   | first_acquisition | the script | bid after steady play (energy spent; a bid only drew a counter) | bid first, then follow the counter |

   Final table (`tst.balance.m65.run_table`, 4 workers): found_and_ship 10/10 sensible, 0/10 passive; series_a 10/10, 0/10; rival_war 10/10, 0/10; scale_to_ipo 10/10, 0/10; first_acquisition 10/10, 0/10. The guard is nightly (`tests/balance/test_m65_balance.py`); unit tests play chapter 1 on seed 1 both ways.
10. **History's crash** was verified on the audit's own save (`tools/v6_save.py ... audit --strategy full_integrator --turns 200 --seed 1`): HTTP 500 before the fix, 200 with 4,695 rows after.

11. **An inherited miss (CLAUDE.md section 9 rule 3):** `check (timing)`'s M60 late-month budget is red on `main` itself: run 47185755916 on b6e86ef (M65's base) failed `test_a_late_v6_month[2100]` (adjusted worst 1,044 ms against 1,000 ms). On M65's branch (run 47204055737 on 03716cc) the 2069 month read 1,033 ms worst and 2100 passed. M65 changes nothing in a normal month (the tutorial's checks run only in tutorial saves; What next and the cards are read by the API, not the turn), so the reading is the runner's variance around a budget `main` already misses. It is not M65's to fix; the next performance or engineering milestone owns it.

## Follow-ups

1. `import tst.sim.fx.cfo` on its own fails with a circular import (`tst.sim.fx.actions` ↔ `tst.sim.actions`); it works once `tst.sim.actions` is loaded, as in the API and the turn. M65's What next test imports `tst.sim.actions` first. A fix belongs to the currency system's owner.
2. Chapter 5's acquisition closes almost at once in the script (turns 108-110 of a 2019-2020 window); a later balance pass could make the integration step take longer so the chapter teaches integration more.
3. The tutorial set could join M25's achievements screen as its own section once M66 settles the navigation.
4. M62's strategies, once merged, could drive chapter 3's rival instead of a fixed start.
