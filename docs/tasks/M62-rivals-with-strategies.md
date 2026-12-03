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

(filled in by the session)

## Follow-ups

(filled in by the session)
