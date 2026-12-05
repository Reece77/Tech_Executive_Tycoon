# M62: Rivals with strategies (v7, lane A)

**Goal:** rivals play like opponents, not formulas. Each one has a multi-year strategy it revises, reacts to the player and to the others, and remembers what was done to it. The player learns all of this only through what a real executive could observe.

**Builds on:** `tst/sim/rivals/` (decisions, launches, poaching, startups, characters and personalities, CEO knowledge), M28's living world and rival groups, M23a's controls, M47–M49's conversations · **Known misses owned here:** `V5.cells`, `V5.cats`, `M51.T2.hard_rivals` · **Depends on:** `m61-done`, `m56-done` (state in sim-core's sub-state shape) · **Lane:** A, alongside M63 (lane A2), M65 (lane B) and M59b (engineering)

## Design (defaults from the v7 outline; write formulas §67 from this as sub-task 1)

1. **Archetypes:** a rival company holds one strategy at a time. The strategies are:
   - `cost_leader` (price below the market, scale, thin margins);
   - `premium_innovator` (research, quality, high prices);
   - `fast_follower` (enters categories others proved, 12–24 months late, at lower cost);
   - `consolidator` (buys rivals and startups);
   - `vertical_integrator` (builds or buys up its chain);
   - `platform_builder` (stores, developers, lock-in);
   - `harvester` (a mature business run for cash: little research, buy-backs).

   Each archetype is a set of weights on the existing decision levers (price factor, research share, entry rule, acquisition appetite, capex share, marketing share). It is data in `rivals.yaml`, not new code paths per archetype. The real companies' 2010 strategies are set from history (Apple premium_innovator, Dell cost_leader, Oracle consolidator, and so on: sources tagged as before).
2. **The yearly review:** each January a rival scores its strategy against its results (growth, margin, share, cash) and its leader's personality, and may switch. A switch is rare (a base `strategy.switch_base` a year, raised by two bad years or a new CEO) and is announced through the actions that follow, not a label.
3. **Reactions** (within the month, from what the rival can see: prices, launches, shares, news):
   - a **price war** when a rival loses share to a lower price in its core category;
   - **copying** a breakout category (share growth over a threshold) by fast followers and platform builders;
   - **buying a threat** (consolidators, at a startup or small rival growing in their core);
   - **poaching**: the rival's appetite comes from its strategy; whom it targets and whether they go is M63's (`poaching.py` belongs to M63; M62 sets `poach_appetite` on the strategy).
4. **Memory:** a ledger of relations between companies (−100 to +100):
   - a hostile bid, a poaching or a price war lowers it;
   - a joint venture, supply deal or licence raises it.

   Relations decay toward 0 (`relations.decay` a year). They change reactions (a grudge makes a price war likelier and a deal harder; an ally sells at better terms) and are read by M47's negotiation zones as a small shift (bounded).
5. **What the player sees** (CLAUDE.md §8): the **Rival Intelligence** screen shows each rival's observed moves, its leader's statements (M29.4's voices), the news, and **your analysts' guess** at its strategy with a confidence. The guess is computed only from observed moves, so it can be wrong and is wrong more often with weak analysts (the player's strategy staff's skill). The true archetype, switch draws and relation scores are hidden. Relations show as a qualitative stance ("hostile", "cool", "neutral", "warm", "allied") from observed events only.
6. **Rival founding (V5.cells, V5.cats):** startups are founded in categories by the strategies of the investors and rivals active in them: a hot category draws fast followers, and an empty one draws premium innovators. Spreading foundings across categories is the lever for both misses.
7. **Stream:** `strategy` (77): `(0, company id, year)` the review's switch draw; `(1, company id, month, kind)` a reaction's draw. ADR-0013 rows, keyed by stable company ids (review 10 ruling 3).

## Lane

- Its own session, in its **own clone or worktree**, on branch `m62-rivals` from `main`.
- **Owns:** `tst/sim/rivals/` except `poaching.py`, `rivals.yaml` (new), the relations ledger, the Rival Intelligence screen (under World, beside Competitors, on M64's `PageLayout` and table), formulas §67, `tst/balance/m62.py`.
- **Must not edit** M63's people and poaching files, or M65's onboarding.
- Shared: `balance.yaml`, `incumbents.yaml`, ADR-0013, CHANGELOG (keep both sides).
- **No fixed merge order:** the first ready merges first.
- CLAUDE.md §9's decision rules apply.

## Sub-tasks (commit after each)

1. **Formulas §67 and data:** the archetypes' lever weights, the real companies' 2010 strategies with sources, `strategy.*` and `relations.*` keys, stream `strategy`, migration and data dictionary.
2. **Strategies and the yearly review.** **Test:** the history fingerprint holds to 2025: rivals' pinned lines are unchanged before 2026, and strategies act only through levers left free before then (as M28 did).
3. **Reactions:** price wars, copying, buying threats, and the poaching appetite for M63.
4. **Relations memory** and its effect on reactions and negotiations (bounded).
5. **Rival founding** by strategy (V5.cells, V5.cats).
6. **Rival Intelligence screen** with the analysts' guess. **Hidden-value paired-state test** (review 10's standard): two states differing only in a rival's true archetype, switch draws or relation score give byte-identical API JSON and prompts until a move reveals them.
7. **Targets** (printed, formulas §67.8):
   - **strategies diverge:** two rivals in one category with different archetypes differ in price by at least 15% and in research share by at least 30% in median;
   - **reactions bite:** a player who undercuts a cost leader's core category by 20% meets a price war within 12 months on at least 6 of 10 seeds;
   - **memory lasts:** a hostile bid's relation is still below neutral 3 years later on at least 7 of 10 seeds;
   - **the guess is fair:** the analysts' guess is right 60–85% of the time with average analysts and lower with weak ones;
   - **V5.cells, V5.cats and M51.T2.hard_rivals** met, rows removed;
   - **no strategy dominates the player:** V2 and V4 bands hold.
8. **Close-out:**
   - **Playwright:** the Rival Intelligence screen; a price war in the news after undercutting;
   - CHANGELOG, README index row;
   - merge with `Milestone-Tag: m62-done` and confirm the tag.

## Acceptance criteria

- [ ] History to 2025 holds; every earlier guard holds on the combined code (or rules 1–4).
- [ ] The paired-state hidden-value test passes; no true archetype or relation score reaches the API or a prompt.
- [ ] §67.8's targets printed and met; the three owned known misses closed.
- [ ] `make check`, `make check-timing`, `determinism` and CI `e2e` green; merged with `Milestone-Tag: m62-done`.

## Decisions made

1. **State:** the strategy sub-state (`rival_strategy`) is appended to `STATE_FIELDS` as its own group, persisted in `strategy_record` (migration `0073_m62`, schema 73, after M63's `0072_m63`); streams `strategy` (77) for the reactions `(1, *rival, month, i)` (i = 0 price war, 1 copy, 2 buy threat, 3 research programme), `strategy_review` (79) for the yearly review `(0, year, *rival)` and `strategy_guess` (80) for the guess `(2, year, *rival)`: ADR-0013's one name per call site (the brief's one stream became three when the call-site guard caught it; 78 is M63's `careers`).
2. **History:** everything in §67 is gated by `strategy.from_turn` = 192 (January 2026), or from the first month with the `hard_rivals` challenge; M28's history test (seed 1) passes on the branch.
3. **Levers:** the `marketing` lever is the brand push's weight; the default for an `aggressive` personality with no sourced strategy is `platform_builder`; relation events come from the player's own deals (bids, poaching, wars, joint ventures, supply deals, licences).
4. **Copying:** a breakout is a product whose share rose by `copy.growth` = 0.010 (was 0.06 in the outline; observed gains are about 0.01) to at least `copy.min_share` 0.08; at most `copy.per_breakout` = 2 rivals copy one breakout, and only rivals whose core category is a startup category copy (without these, 40 rivals copied one product). `buy_threat.gain` = 0.006.
5. **Share gain of a new product:** a product with less history than the window counts its whole share as its gain (it read 0 for six months, so an undercut never triggered a war).
6. **Research:** target 1's research share is measured only over months in which a rival had a research domain (21.6: most rivals can't research), for rivals with at least 12 such months. A research-led archetype also starts a programme each month with chance `strategy.research_rate` (1.0) x (research lever - 1), in its neediest domain among those with room before the next era (decision 19); the research candidate's need is multiplied by min(1, research lever). Research levers: cost_leader 0.4, fast_follower and consolidator 0.6, vertical 1.3, platform 1.4.
7. **Prices:** each January a strategic rival moves its priced home segments `reposition.yearly` = 0.5 of the log gap toward reference x price_factor (not in a price war). Price factors: fast_follower 0.85, consolidator 1.05, vertical 1.12, harvester 1.20; action weights retuned in `rivals.yaml` so moves tell archetypes apart.
8. **The guess (67.6):** each archetype's expected move mix is `base_k x m_a,k / sum`, with `guess.base` the move-kind shares of a rival at levers 1 (read from seed 1's decade), plus the observed price position at `price_weight` 300; `noise_sd` 0.8 at average skill. Readings: 65% average, 61% weak (seeds 1-10, 9,325 readings).
9. **Targets 2 and 3** are set up by injection in `tst/balance/m62.py`: the player's copy of the largest cost leader's core product at 80% of its price (`place_undercut`, also used by the e2e save), and a `hostile_bid` relation event (`relate`) for the largest strategic rival.
10. **Screen:** Rival Intelligence is a tab of the Competitors destination (`competitors/intelligence`), keeping the nav at 30 destinations.
11. **Sub-tasks 3 and 4** were committed together (relations feed the reactions' chances).
12. **Turn time:** the reactions' lookups are indexed (`derived`/`from_inputs` memos for the last bid, share gainers and revenue) so `check (timing)` stays under 1,000 ms runner-adjusted at 2100.
13. **Turn time, further (CLAUDE.md section 9 rule 6):** `check (timing)` failed twice on slow runners (x1.9): M60's 2069 worst 1,008-1,056 ms adjusted, and M28's raw 1.0 s limit for a 2039 month with the world (1,056-1,061 ms). Fixes, each with identical results (the 2036 and 2039 states digest the same month for month): a reaction draws first and searches for its target only when the draw could pass (`strategy.price_war`, `copy`, `buy_threat` use the bound `chance x (1 + grudge)`); a reaction's cheap necessary condition (a top gain above the threshold, any breakout) is checked before its draw; the breakouts, share gainers and top gains are kept per share history and product tuple (`from_all`), not per state. Readings on 0ab16c71 (run 47247651151): M28 622 ms raw; M60 adjusted median/worst 695/818 ms (2069) and 737/957 ms (2100). What remains is the bigger world (a 2039 month has 315 products against main's 238, 99 rival products launched against 22, 56 copies): 1.01 s against 0.83 s locally. An experiment with `copy.per_breakout` 1 gave 0.99 s (2%), so it stays 2. `main` itself reads over budget on slow runners (M65's decision 11: 2100 worst 1,044 ms on b6e86ef). On 9d999062 the push run's 2100 worst read 1,039 ms (one month of ten at 1,199 ms raw; median 752 ms) and the pull request's run of the same commit read 868 ms worst (2069 880 ms, M28 751 ms). `main`'s last five `check (timing)` runs read 804-1,044 ms worst at 2100 (one failure, run 47185755916), so the miss is runner variance around a budget `main` also misses (rule 3); the next performance milestone owns it. On cca66252 the push run read 723/942 ms (2069) and 761/921 ms (2100) and passed; the pull request's run, while the weekly's 32 jobs ran, read 851/1,062 and 841/1,009 ms (runner x0.95). M62's own code costs no measurable time: the same 2069 save, locally, with `strategy.from_turn` moved past the save (no strategies) read medians 1,285 and 1,339 ms against 1,226 and 1,243 ms with them, eight months each; cProfile puts the reactions at about 2% of a month. What remains is the bigger world the strategies make. Then, on M28's 2039 turn (the same run as main, seed 1; the branch at 1.33-1.44x main's time locally, 1,119 ms on a x1.9 runner against main's 689-820 ms on x1.8-2.0), the rival month's indexes were made proportional to what changes, with identical results (M30's state cache and the memo check pass): the moves index extends the last one instead of rescanning every move, a cooling check reads an index of the running effects, the served-abroad totals and the live priced segments are kept with their input tuples, and a reaction looks up its core category only when some gain could trigger it. Locally M28 then read 689 and 777 ms against main's 654 and 662 (1.04-1.19x). CI's `check (timing)` restores the newest timing save of its branch, else main's: until this branch had its own (`timing-saves` dispatched on 6d7b58d4), it played main's 2069 world with every rival's strategy switched on at once (median 793-851 ms adjusted, worst 1,006-1,062). On the branch's own saves (push run 47335271089 re-run, 9db56898): 2069 median 792 ms and worst 998 ms, 2100 766 and 964 ms (x1.84), M28 821 ms; the pull request's run of 9db56898 passed too. The margin is small, as main's is (worst 874-1,044 ms over its last nine runs).
14. **Streams, one name per call site:** the review and the guess draw from their own streams, `strategy_review` (79) and `strategy_guess` (80), not from `strategy` with a leading key (the call-site guard); 78 is M63's.
15. **Fixtures:** M30's state cache, M37's pre-2040 reference and M45's dynasty fixture were re-recorded on CI (weekly `record-fixture` parts, run 47223189298 on 70fc972); M32's history to 2025 came back byte-identical. M50b's identity fixture was re-recorded locally after checking every month digests the same with the `rival_strategy` group left out. Reasons in `CHANGELOG.md`.
16. **M43r's same-code replay:** at `research_rate` 1.0 with no bound a rival's programme pulled brain-computer interfaces (a dynasty-years era) to December 2039, which M37's reference arm gates differently, so the replay broke. Lowering the rate to 0.5 fixed that replay but not M37's same-code differential (decision 19), which the margin fixes at any rate.
17. **Nightly S2 (seed luck, rule 4):** the nightly balance on 877fff9 read S2's worker-minutes 142.9 against 140; `main`'s nightlies read 124.6-188.1 over the same week, and the nightly on 70fc972 (run 47223194994) passed it. Runner noise, not M62's.
18. **E2E:** flow (b) finds the Intelligence filter by test id; M64's shared toolbar made it a `searchbox`, so `getByRole('textbox')` waited out the 15-minute limit in the nightly's e2e shard 4. `m62.spec.ts` is in `frontend/e2e/durations.json` at 150 s (CI measured (a) at 102 s; (b) 22 s locally).
19. **Research programmes stop short of the next era (M37's same-code differential, rule 2):** the nightly on 9d999062 failed `test_52_5_target_1_same_code_differential` on 8 standard runs: in the reference arm (dynasty years shifted later) research-led rivals pulled brain-computer interfaces to 2028 (turns 225-228, 187-222 months early). A programme restarted whenever none ran, so research-led device rivals held leads near 60 (`main`: none in 2039), against the 24 points that era needs. Requiring need above 0 only moved it to 2030 (leaders leapfrog). Now a programme starts only in a domain where the rival's level is more than `strategy.research_margin` = 15 lead points below the threshold of the domain's next era not yet here, dynasty years' included. That set is the same in both arms, and one project adds at most about 6 x 1.6 + a 5-point breakthrough, so a programme never pulls an era forward itself; 21.6's own research and the player still do. Seeds integrator 1 and 2 and research_heavy 3 now match the reference to December 2039 (locally). With the bound, `research_rate` went back to 1.0 (0.5 read a 29% research gap). Targets re-read at 1.0: all met (table). The state fixtures were re-recorded again (CHANGELOG).
20. **CI shards (docs/ci.md, rebalancing):** after merging M63, `check (shard 4/6)` ran into its 30-minute limit on 6d7b58d4 (twice) with its tests done at 30:00, though the suite's measured total equals main's (256 against 273 CI minutes over the same tests): the committed durations no longer matched what CI measures, so the split put 66.2 measured weighted minutes on shard 4 and 48 on shard 1. Fixes, as docs/ci.md says: `backend/tests/durations.json` is the CI-measured file (the nightly's four `durations-backend-check-N` pieces of run 47327239452, merged by `tools/ci_durations.py`); `CHECK_FACTOR` refitted to 28.3 / 66.2 (at least 28.3 minutes of pytest on the cancelled shard); balanced six shards still predicted 26.5 minutes (88%) and seven 23.1 (77%), so `check` runs as eight shards (predicted 20.5 minutes, 68%). The required check is the summary job `check`, unchanged.
21. **M46's listed-capital guard (rule 3, inherited):** the nightly on 6d7b58d4 (run 47327239452, shard 4) failed `test_listed_capital_pays` at a paired lift of 0.01918 against 0.05. `main` at 185edcc3 (M63 merged), run locally in its own worktree, reads the identical 0.01918333 (M63's own branch read 0.0110 in run 47199657602; `main` before M63 passed). The run is 120 months from 2010, all before `strategy.from_turn` 192, so M62 cannot move it: inherited from M63, for the next balance milestone. The nightly's shard 5 reached its 3-hour limit with no test reported (`main`'s scheduled nightly 47267089016 hit the same limit on shard 1); re-run on its own.
22. **Timing margin, second pass (rule 6):** the push run of f8898585 read M60 2069 at an adjusted 910 ms median and 1131 ms worst (the PR run of the same commit 792 / 998 ms); `main` reads 10.0 workloads a month there, the branch 11.3-13.0. Two more steps made proportional with identical results (golden and the rival tests unchanged): `share_change` reads an index kept per segment-shares tuple instead of scanning every row for each rival product-segment, and `candidates` finds `player_target` once a call instead of once a segment. M62's own code is then about 2.5% of a profiled month (56 of 2,262 ms), and on `main`'s save on one machine the branch is within noise of `main` (1,362 against 1,341 ms, 1,301 against 1,228). The worst-month guard is inherited (rule 3): `main` at 185edcc3, its own timing job re-run on its own save (369 companies), reads worst 1,004 ms at x1.87 and 1,104 ms at x1.01 (fails both); the branch on that save reads 1,059 ms at x1.22 and 1,040 ms at x1.38. Medians pass on both sides (800-867 ms `main`, 821-910 ms branch). Fixed on `main` before M62 merged, by Reece's decision (2026-12-05), in PR #131 (merge 4721d994): April 2069's CEO pitches kept `category_fit` and the antitrust market table per state (about 700 ms of that month), and June's candidate prune reads its backlog a chunk at a time, at most 1,500 people a June instead of 3,000 (the 2100 save's worst month; its timing save is written whole, so it carries a 90-year backlog). Results unchanged. On #131's CI: 2069 worst 935 ms (x1.08) and 796 ms (x1.91), 2100 worst 960 ms (x1.09) and 786 ms (x1.92). The runner calibration (the same code reads 9.8-10.1 workloads a month on slow runners and 11.4-13.0 on fast ones) is a follow-up for whoever owns M60's guard.

### Targets (seeds 1-10, `tools/m62_targets.py`)

| Target | Reading | Band |
|---|---|---|
| T1 price | median gap 24% over 2,329 pairs | >= 15% |
| T1 research | median gap 33% at research_rate 1.0 (29% at 0.5, both with research_margin 15) | >= 30% |
| T2 | price war within 12 months on 10 of 10 seeds | >= 6 |
| T3 | below neutral 3 years after a bid on 10 of 10 (score -16.9) | >= 7 |
| T4 | right 64% average, 60% weak (8,991 readings) | 60-85%, weak lower |

## Follow-ups

- The guess's `base` move shares were read from seed 1's decade; if later milestones change the move mix (M63's poaching, M67's tuning), re-read them so target 4 stays in band.
- Targets 2 and 3 are set up by injection (`place_undercut`, `relate`); a scripted player who prices and bids through the API would test the same path end to end.
- `tools/m62_targets.py` is not a nightly guard yet; the next balance milestone (M67) could add it at seeds 1-30.
- Many rivals never get a research domain (21.6), so research divergence rests on the minority that do; widening the tech tree's rival domains is a design question for v7's R&D work.
