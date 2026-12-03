# v7 outline: depth and the player's experience

**Status: OUTLINE (2026-11-29).** Reece's decision (2026-11-29): **A then B**: first depth over breadth (a balance pass that turns every suite green, then deeper rivals and people), then the player's experience (onboarding, a tutorial campaign and an interface that fits the game's size). No new industries in v7.

## Why

Six versions added systems faster than balance and interface kept up. On `main` after v6.1.0:

- **15 known misses** are owned by v7, and several nightly and weekly checks are **red and carried**: research_heavy wins 6 of 10 (V1 at most 5, V2.wins at most 4); the CEO script reads 1.53× the field (V4, bound 1.47×); the platform owner 0.76–0.83× (V4.T1.1); litho_bet 0.89× (V4.T1.3); ev_integrator 0.70–0.88× and space_and_defence 0.90× (V5.T1); M31's own store 4.1% (at least 5%); M50's target 2; V5.cells for research_heavy 31% empty. While the suites are red, a new failure looks like a known one.
- The interface has **69 routes, 53 in the navigation and 57 screen files**, built milestone by milestone. Onboarding (M29) predates telecom, banks, media, conversations and the editor.

## Reece's decisions (2026-11-29)

1. **A then B.**
2. **M56 (the shared core) now** (2026-11-29), between rounds 1 and 2, so M62 and M63 add their state in sim-core's shape.
3. Defaults for the rest (below), to be confirmed brief by brief.

## Defaults (product manager)

- **Rival AI depth:** rivals choose a **multi-year strategy** (an archetype with goals, such as cost leader, premium innovator, fast follower, consolidator or vertical integrator) and revise it at a yearly review. They **react to the player and to each other** (price wars, poaching key people, copying a breakout category, buying a threat), and **remember**: grudges after a hostile bid or a poaching, and alliances after a joint venture or supply deal. All of it is visible only through what a player could observe: moves, statements, news and leaks. The hidden-value rules hold.
- **People depth (Football Manager's heart):** careers with **ambitions** (title, money, impact, autonomy, family); promises and their consequences; **mentoring** pairs; **team chemistry** from personalities working together; **contract talks** through M47's negotiation engine; rivals' poaching of the player's stars and the player's of theirs; morale with stated **reasons**.
- **Onboarding:** three entry paths: a **tutorial campaign**, a **guided standard game** (M29's, brought up to date) and **expert** (no help). Contextual tips the first time each system unlocks, as M29's progressive unlocking does.
- **The tutorial campaign:** about five chapters, each a scenario with a goal (M51's machinery):
  1. found and ship;
  2. hire and grow to a Series A;
  3. compete, with your first rival war;
  4. scale to an IPO;
  5. a conglomerate's first acquisition.
- **Interface:** audit every screen. Merge or regroup to about 30 top-level destinations. Use one table component everywhere, global search, consistent Explain, and keyboard navigation. Information density stays Football Manager's: tidier, not sparser.

## Milestones

| # | Milestone | Direction | Round | Notes |
| --- | --- | --- | --- | --- |
| **M61** | **v7 balance pass one:** every nightly and weekly check green on `main`; every known miss met or re-owned with a v7 milestone id | A | 1 | owns balance keys and scripts |
| **M64** | **Interface audit and information architecture:** a screen-by-screen audit, a new navigation map, the shared table and layout components, global search | B | 1 | front end and docs; no engine change |
| **M56** | **The shared core:** TST onto sim-core (streams, money, dmath, errors, books, persistence, LLM packages, the state as sub-states) with identical results, proved by the state cache under PT-M19b's mapping | engineering | done | Reece, 2026-11-29: "56 now"; merged 2026-12-01 (`m56-done`), before M61 started |
| **M62** | **Rivals with strategies:** archetypes, yearly reviews, reactions, memory, the Rival Intelligence screen | A | 2 | after M56 |
| **M63** | **People depth:** ambitions, promises, mentoring, chemistry, contract talks, poaching, morale reasons | A | 2 | after M56, beside M62 |
| **M65** | **Onboarding and the tutorial campaign** | B | 2 | after M64 |
| **M59b** | **The nightly at scale:** nightly and weekly jobs inside their limits; stable turn-time verdicts | engineering | 2 | after M61 (M61 found three shards cancelled at 180 minutes) |
| **M66** | **Screen consolidation:** apply M64's map to every screen | B | 3 | after M64, M62 and M63 (new screens land first) |
| **M67** | **v7 balance and polish; closes v7;** release v7.0.0 | — | 3 | last |

Also: Codex and Fable review 11 after round 2, and the 1995 start (M50c) whenever Reece wants it, as a separate lane.

## Open until the briefs

- Whether rivals' strategies are shown as a guessed label on the Rival Intelligence screen (default: yes, as the player's analysts' best guess, which can be wrong).
- Whether the tutorial campaign counts toward achievements (default: its own set).
- Whether to keep every v6 screen reachable from the navigation, or put rare ones behind search (default: the audit decides by use).
