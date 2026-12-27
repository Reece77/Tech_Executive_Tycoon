# Roadmap after v3

**Status: AGREED (Reece, 2026-11-09).** The product manager's plan from v3's close to v5. Detailed plans live in `docs/v2-roadmap.md` (done), `docs/v3-outline.md` (v3) and `docs/ideas-backlog.md` (everything not yet scheduled).

## Where the game stands (2026-11-09)

v1, v2 and v3 are built: a founder-to-conglomerate game with people, products, research, cloud, hardware, chips, capital markets, acquisitions, a holding company, a mineral chain from exploration to fabs, geopolitics, the founder's personal life and investing, and quality-of-life tools. The engineering is healthy: deterministic, exact money, five outside reviews' fixes, and CI guarding `main` with `check` and `e2e`.

**Three product risks, which matter more than new content:**
1. **The world is shallower than the player.** Foundries, refiners and miners are data-driven; rivals don't form groups; rivals weren't under export controls (fixed in M23a). Capitalism Lab works because rivals play the same game.
2. **Nobody has played the full game.** Every playtest so far used constructed saves; balance has been tuned against scripts.
3. **Complexity has outgrown the experience.** About 40 screens, many new concepts, and a PowerShell setup to start the game.

## Decisions (Reece, 2026-11-09)

- **v3.5 comes before v4.**
- **Automate anything:** every area gets an "auto-manage" switch, Football Manager-style, so the player plays at whatever depth they like. "That is what makes FM fun."
- **Reece plays one full 30-year campaign** (2010–2039, with Continue until) after M23, before v4 is built.

## Phase 1: close v3

| Step | What |
| --- | --- |
| Playtest 5 and Codex review 5 | in parallel, now |
| **M23a, v3 integration** (lane A) | fabs, mines and refineries supply the whole group; rivals under export controls; choosing a facility's country; tariffs in transfer prices; Codex review 5's fixes; Reece's playtest 5 notes |
| **M23b, v3 balance** (lane B) | 30-year runs across the full chain; carried known misses (V3.ai, V5's launch cells, M16's T3 and T4); new strategies (a full vertical integrator); carried follow-ups |
| v3 retrospective | including what to cut or simplify |

## Phase 2: v3.5, "a game you can actually play"

**Reece's decisions (2026-11-11):** every area can be automated, but one-off decisions need his approval; each delegate has a money limit; a monthly digest; delegates can be bad, so staff matter.

| Milestone | Lane | What | Brief |
| --- | --- | --- | --- |
| **M27a, automation everywhere** | A | areas and owners (seat holders, the CEO, area leads, subsidiary CEOs); money limits and one-offs that always need approval; quality from true skills and a workload in energy; routine events; the monthly digest; the Automation screen (formulas §40) | `docs/tasks/M27a-automation-everywhere.md` |
| **M27b, automation for the chain** | A, after M27a | device production, supply, exploration, mines and refineries, fabs, government affairs, corporate development (§40.7) | `docs/tasks/M27b-automation-for-the-chain.md` (revised 2026-11-14) |
| **M28, a living world** | B, merges last | chain companies as companies, supply-driven prices from 2026, rival groups and bids, China's catch-up, regional cycles, World news and company pages (§41) | `docs/tasks/M28-a-living-world.md` |
| **M29, onboarding, navigation and the launcher** | C, merges first | double-click launcher, progressive unlocking, guided first year, What next, inbox tabs, grouped navigation and a command palette (§42) | `docs/tasks/M29-onboarding-navigation-and-launcher.md` |
| **M30, performance at scale** | after M28 | faster 2039 turns, Holiday, saves and screens with identical results | `docs/tasks/M30-performance-at-scale.md` |
| **Reece's 30-year campaign** | — | one game, 2010–2039, started after `m23b-done` on `main`; saves upgrade as v3.5 merges, and its notes shape v3.5's last fixes and v4 | campaign log page |

M27a, M28 and M29 start together once `m23b-done` exists; Codex review 6 (all of v3) runs alongside them.

**Status (2026-11-14):** M29, M27a and M28 merged. M28r (an M21 guard after M28), M27b, M30 and v4's M31 run next, in parallel.

**Product manager rulings (2026-11-14):** M28's §41.8 target 2 ("markets respond", band 15–40%) read a 12% median drop, because rivals respond by building less and the price recovers by 2032–33. Accepted as met in spirit and recorded; the band stays for v4's power and platform work to revisit.

## Phase 3: v4, power, platforms and regulation

**Reece's decisions (2026-11-13, "defaults"):** an own app store and developer ecosystem, with rivals' stores as competitors and gatekeepers; power contracts and owned plants (from stage 4); break-ups possible but rare, visible and warned years ahead; EUV first as a chokepoint, own tools as a late, very expensive research path. Outline: `docs/v4-outline.md`.

| Milestone | Lane | Starts |
| --- | --- | --- |
| M31, platforms and ecosystems | C | after `m27a-done` (about 2026-11-17) |
| M32, power and owned plants | A, merges last | now (brief `docs/tasks/M32-power-and-owned-plants.md`, formulas §46) |
| M33, semiconductor equipment (EUV) | B, merges second | now (brief `docs/tasks/M33-semiconductor-equipment.md`, formulas §47) |
| M34, regulation with teeth | C, merges first | now (brief `docs/tasks/M34-regulation-with-teeth.md`, formulas §48) |
| M35a, v4 polish and engineering | A, merges first | now (brief `docs/tasks/M35a-v4-polish-and-engineering.md`) |
| M35b, v4 balance | B, closes v4 | now; tunes after `m35a-done` (brief `docs/tasks/M35b-v4-balance.md`) |

### v4 status (M35b, 2026-11-16): closed

All of v4 is built and merged: platforms (M31), power (M32), equipment (M33), regulation (M34), the polish and engineering pass (M35a) and the balance pass (M35b, `m35b-done`). On the combined code the four v4 strategies are viable and none dominates (formulas §51: T1-T4 printed weekly on seeds 1-30), and M31-M34's own targets and the v3 targets hold, apart from the known misses recorded in `docs/tasks/M35b-v4-balance.md` (T6). What M35b found and changed is in its "Decisions made"; what is left is in its "Follow-ups".

## Phase 4: v5, the dynasty and new industries

**Reece's decisions (2026-11-14, "defaults", plus pharmaceuticals):** play the heir, with the old founder as board adviser; an optional dynasty mode to 2069; electric vehicles and robotics first, then space, medical devices and pharmaceuticals; realistic approval stages. Outline: `docs/v5-outline.md`.

| Milestone | Starts |
| --- | --- |
| M36, family and succession | now, as a fourth lane (brief `docs/tasks/M36-family-and-succession.md`, formulas §45) |
| M37, dynasty mode (the second 30 years) | now, lane E; merges after M38 and M41 (brief `docs/tasks/M37-dynasty-mode.md`, formulas §52) |
| M38, electric vehicles | now, lane C beside M35; merges after `m35b-done` (brief `docs/tasks/M38-electric-vehicles.md`, formulas §49) |
| M39, robotics and robotaxis | now, lane F; merges after M41 and M37 (brief `docs/tasks/M39-robotics-and-robotaxis.md`, formulas §53) |
| M40, space and satellites | lane I after M39 merges; merges after M43a and M42 (brief `docs/tasks/M40-space-and-satellites.md`, formulas §56) |
| M41, medical devices | now, lane D; merges after `m35b-done` and M38 (brief `docs/tasks/M41-medical-devices.md`, formulas §50) |
| M42, pharmaceuticals | lane H after M39 merges; merges after M43a (brief `docs/tasks/M42-pharmaceuticals.md`, formulas §55) |
| M44, defence and government contracts | lane K now; merges after `m40-done` (brief `docs/tasks/M44-defence-and-government.md`, formulas §57) |
| M43a, market sizes and saturation | now, lane G; merges after M39 (brief `docs/tasks/M43a-market-sizes-and-saturation.md`, formulas §54): closes M37's runaway economy |
| M45, performance at scale, part two | lane J after `m43a-done` (brief `docs/tasks/M45-performance-at-scale-part-two.md`): rival decisions and per-turn saving proportional; both 2039 saves back to 400 ms; a 2069 turn under 500 ms |
| M43, v5 balance and the conglomerate view | lane L now (measurement and the view); tunes and merges after M42, M40 and M44; closes v5 (brief `docs/tasks/M43-v5-balance-and-conglomerate-view.md`) |

### v5 status (M43, 2026-11-21): closed

All of v5 is built and merged: family and succession (M36), dynasty mode to 2069 (M37), electric vehicles (M38), robotics and robotaxis (M39), space and satellites (M40), medical devices (M41), pharmaceuticals (M42), defence and government contracts (M44), market sizes and saturation (M43a), performance at scale (M45) and the balance pass with the conglomerate view (M43, `m43-done`). On the combined code the five v5 strategies are viable and none dominates over 30 years (T1-T2, seeds 1-20, printed weekly), each v5 system's targets hold (T3), and technology stays under 15% of world GDP to 2069 (T6), apart from the known misses recorded in `docs/tasks/M43-v5-balance-and-conglomerate-view.md` (V4, V4.T2, M37's 2069 month, owned by v6). What M43 found and changed is in its "Decisions made"; what is left, including whether a sensible founder can deploy listed capital at a positive return (M46), is in its "Follow-ups".

## Phase 5: v6, conversations, scenarios and more of the world

**Reece's decision (2026-11-21):** all three directions: conversations (A), scenarios (B), and new industries (C). Outline: `docs/v6-outline.md`.

**Status (2026-11-25):** M46–M51, M53 and M58 are merged, and v6.0.0 is released (the first installer). Round 4 runs M54 (lane A), M55 (lane B) and M52 (lane C) in parallel: no lane waits for another. Still to brief: the 2000 and 1995 starts, M57 (v6 balance, which owns the known misses) and the performance pass.

| Milestone | Direction |
| --- | --- |
| M46, v6 balance pass one (v5's carried misses) | — |
| M47, negotiations by conversation | A |
| M48, board meetings, earnings calls and investor days | A |
| M49, press conferences, interviews and one-to-ones | A |
| M50, start years (2008, 2000, 1995) | B |
| M51, scenarios and challenges | B |
| M52, the editor and sandbox | B |
| M53, telecom | C |
| M54, financial services (banking, payments, insurance, currencies) | C |
| M55, media and entertainment | C |
| M56, the shared core (moved to v7, between rounds 1 and 2; Reece 2026-11-29) | engineering |
| M58, a real executable with automatic updates | engineering, early |
| M59, CI at scale: parallel `check` and `e2e`, cached fixtures (after M55, before the rest) | engineering |
| M57r-A and M57r-B, review 10's fixes (done; v6.0.1 released) | engineering |
| M60, v6 performance | engineering |
| M50b, the 2000 start (M50c: 1995 later) | B |
| M57, v6 balance and polish; closes v6 and releases v6.1.0 | — |

### v6 status (M57, 2026-11-28): closed

All of v6 is built and merged: the first balance pass (M46), negotiations, meetings and talks (M47-M49), the 2008 start (M50), scenarios and challenges (M51), the editor and sandbox (M52), telecom (M53), financial services and currencies (M54), media and entertainment (M55), the real executable (M58), CI at scale (M59), review 10's fixes (M57r-A, M57r-B; v6.0.1), performance (M60) and the balance and polish pass (M57, `m57-done`; v6.1.0). The three v6 strategies (a telecom operator, a bank-owning group, a media studio) are viable over 30 years and none dominates (seeds 1-20, printed weekly). Every known miss is closed or carried to v7 with its reading, no bound widened; the guards that also miss on `main` after M57r are listed in `docs/tasks/M57-v6-balance-and-polish.md`'s "Decisions made" (7 and 9), and what is left in its "Follow-ups".

## Process

- **Codex review every 5–6 milestones**, with findings folded into the next balance or integration milestone rather than a separate fix milestone.
- **Every second playtest on a played save,** not only constructed ones.
- **Before scheduling anything, ask whether something can be removed or automated instead.**
- **Lanes:** up to three at once, with CLAUDE.md §9's decision rules; one named session merges each milestone.

## Phase 6: v7, depth and the player's experience

**Reece's decision (2026-11-29):** A then B: a balance pass that turns every suite green, deeper rivals and people, then onboarding, a tutorial campaign and an interface that fits the game's size. Outline: `docs/v7-outline.md`.

| Milestone | Direction | Round |
| --- | --- | --- |
| M61, v7 balance pass one: done | A | done |
| M64, interface audit and information architecture: done | B | done |
| M56, the shared core (TST onto sim-core): done 2026-12-01 | engineering | done |
| M62, rivals with strategies: done | A | done |
| M63, people depth: done | A | done |
| M65, onboarding and the tutorial campaign: done | B | done |
| M59b, the nightly at scale: done | engineering | done |
| M60c, turn time: done | engineering | done |
| M66, screen consolidation: done | B | done |
| M67, v7 balance and polish; releases v7.0.0: done | — | done |

### v7 status (M67, 2026-12-12): closed

All of v7 is built and merged: the first balance pass (M61), the interface audit (M64), the shared core on sim-core (M56), rivals with strategies (M62), people depth (M63), onboarding and the tutorial campaign (M65), the nightly at scale (M59b), review 11's fixes (M67r-A, M67r-B), turn time (M60c), screen consolidation (M66) and the balance and polish pass (M67, `m67-done`; v7.0.0). The balance scripts play v7's sensible player: they keep promises, mentor, hold one-to-ones, renew and counter at contract talks and answer price wars. Mentoring now teaches with real staff (M63's targets hold). Eight known misses closed; every other one, and seven new ones that also miss on `main` or are seed luck, is carried to v8 with its reading (`backend/tst/balance/known_misses.py`; `docs/tasks/M67-v7-balance-and-polish.md`, "Decisions made").

## Phase 7: v8 (direction after playtest 7)

**Status (2026-12-20, M71r-B):** v7 is complete: v7.0.0 and v7.1.0 released (M56, M59b, M60c, M61–M67). Round 1 is merged (`m68-done`, `m50c-done`, `m70-done`; review 12 and Claude's playtest 7 are in `docs/reviews/` and `docs/playtests/`). Round 2 (2026-12-19), after M69's playtest (polish first, a believable world second, then Football Manager depth) and review 12, runs four lanes in parallel with no fixed merge order. Until Reece names one, the v8 balance pass owns every known miss M67 carried (owner `v8`, open until `v8.0.0`; CLAUDE.md §9; review 11 ruling 8).

| Milestone | Direction | Round |
| --- | --- | --- |
| M68, v8 balance pass one (`m68-done`) | A | 1 |
| M50c, the 1995 start (`m50c-done`) | B | 1 |
| Review 12 (Codex and Fable, of M60c, M66 and M67) | review | 1 |
| M69, Claude's playtest 7 | playtest | 1 |
| M70, the talent pipeline (`m70-done`) | A | 1 |
| M71, the game tells you what matters | A | 2 |
| M72, a believable world | B | 2 |
| M71r-A, review 12's engine, hidden-value and people fixes | C | 2 |
| M71r-B, review 12's guards and CI | D | 2 |
| M73, v8 balance pass two (`m73-done`): 14 of 26 known misses closed, 12 carried in v8 | A | 3 |
| v8, the balance pass that owns M67's carried known misses | — | later |

**v8 round 4 (2026-12-26):** from Claude's playtest 8 of v7.2.0 (20 of 27 bugs fixed; silence still the biggest problem): M76 (the game speaks up), M77 (the board and contracts), M78 (honest scale), and M75 (scouts' reports never exact), after M73.

