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

1. **A proposed deputy waits for the player.** The owner's proposal is not in force until the player agrees, one at a time or all at once. Naming, changing and clearing are free. A declined proposal is not repeated for six months (`automation.repropose_months`), and never names the same person again.
2. **A deputy keeps the area** even if the leaver is then talked into staying. An area still vacant goes back to an owner who withdraws their notice.
3. **"Loses its budget"** is an area that can only spend from its yearly budget (exploration, corporate development) with a budget of 0. Government is not one: it still handles licences. **"Loses its rules"** is an owner with no time for the area two months running. Both are Needs you and What next items; they do not stop a run, because the owner is still there.
4. **Key people leaving:** the brief's two in a quarter, or 10% of key staff in companies with more than 20 of them, so a company of 300 is not stopped every quarter.
5. **Headcount** is measured from the highest of the last six month ends, needs at least two people fewer, and starts again after each notice, so a fall that goes on is said again after another 15%.
6. **"X is leaving"** stays a critical event for seat holders, division presidents, area owners and the most able people who are senior or above. Below senior it is digest news. A lone senior's exit still asks for a counter-offer, so the target script counts it as the routine kind.
7. **What next keeps a place for silence.** Its list has five lines. The first 15-year runs found five rivals' offers in one month pushing out the areas without an owner (23 of 341), so that line and the stalled-areas line are now always among the five.
8. **Holiday names a health warning before an event** when both fall in one month, as Until needed already did (M71). The event still opens as its own dialog.
9. **A Holiday is at most 24 months** (`holiday.max_months`), so the "5-year Holiday" flow uses the longest one the dialog offers, and the targets chain them for 15 years.
10. **Ready to launch** includes a product that lacks only its prices (playtest 8's case). It does not stop a run: the brief lists what does.
11. **`events.template_cooldown_turns` is 24** (was 12). It covers what the director draws. Follow-ups, storyline steps and crises have a cause in the game and keep their own spacing.
12. **Moving an area to another person keeps its terms**, including the money limit unless a new one is given.
13. **Succession target:** a deputy who leaves in the same month as the owner has nobody to step up. The script counts those apart; target 1 still holds them to Needs you.

14. **Someone who left may no longer be loaded.** Their name then comes from `departures`, or is "a former employee". The 2069 timing save found this: the key-people warning could not be written and the month did not play. An owner fired between months shows as the deputy who steps up, or as a vacant area, at once.
15. **Three earlier targets miss on the branch's seeds 1–10** (nightly 52188893933; `main`'s nightly 52181302483 passes them). M76 changes which events come up, so ten-seed readings move. Both sides were read on seeds 11–40 (CLAUDE.md §9 rule 4), `main` at 91633c5f:

    | Target | Band | M76, 1–10 | M76, 11–40 | `main`, 11–40 | Ruling |
    |---|---|---|---|---|---|
    | M11.T2, research pays | ≥ 1.10x | 1.046x | 1.148x | 1.129x | seed luck |
    | M13b.T3, good executives pitch better | ≥ +10 points | +1.7 | +32.1 | +22.5 | seed luck |
    | M14b target 4, bold runs with a rivalry | 5–9 of 10 | 10 | 29 of 30 | 29 of 30 | over the band on `main` too (rule 3) |

    `main` meets all three on seeds 1–10, so this is a judgement, as M73's on M34 target 4 was: over 30 seeds the branch is no worse on any of them. No band, bound or known-miss row changed. The nightly will stay red on these three until the next balance milestone takes them.
16. **One end-to-end test fixed (rule 5):** `m14.spec.ts` (d) left the page right after answering the takeover offer, which cancelled the request on a slow runner. It now waits for the answer to be saved. After the merge `main`'s e2e run 52234206015 failed the same way on `m12b.spec.ts` (c), the launch of a chip. Every e2e flow was then read for a click followed at once by leaving the page: `m36.spec.ts` (c) was the only other one, and both now wait for the save.

## Targets (§70.6), printed

`tst.balance.m76`: seeds 1–10, 15 years of Holidays from a practice save, Critical only, nobody touching the areas left without an owner; one arm with no deputies, one agreeing to every proposed deputy.

| Target | First run | Final | |
|---|---|---|---|
| Nothing dies silently: areas without an owner that reached Needs you the same month | 318 of 341 | **341 of 341** | met (decision 7) |
| Stops matter: share for a health rule or a decision (at least 80%) | 98% of 1,681 | **98%**; 95% leaving approvals out | met |
| Succession works: longest an area with an agreed deputy had no owner (at most 1 month) | 133 months, one case | **0 months**, 51 areas handed over; owner and deputy left together twice | met (decision 13) |
| Turn time under 1,000 ms | | `check (timing)` | met: `check (timing)` passed on a9425aad, with both late saves |

**Card 13 re-played** (`frontend/e2e/playtest/m76-replay.spec.ts`): 15 years through the interface, 40 stops from Feb 2010 to Apr 2025; staff 43 at the first stop, 34 at the last. At every stop What next named every area without an owner. The only server errors were the first follow-up's.

## Follow-ups

- **Next balance milestone:** the three targets in decision 15. M14b target 4 reads 97% of bold runs on seeds 11–40 on both sides, over its 50–90% band.
- **`m65.spec.ts` (a) failed on `main`** after M75's merge (e2e 52206870446): the system card's button was replaced while being clicked (`helpers.ts:44`). Not touched here.

- **The Organisation screen fails in long games (also on `main`; not M76's, CLAUDE.md §9 rule 3).** `pitch_out` (`tst/api/scaleup_views.py:187`) looks up the executive who made a pitch. People who left are no longer loaded once nothing names them (`tst/db/state_io.py:451`), but their pitches are, so `GET /scaleup` and answering a pitch return 500. The save itself is unharmed. For the next fix milestone; `tst.db.repository.person_names` already reads such names.

  | Where | Set-up | Result |
  |---|---|---|
  | M76, card 13 replay | executive 40 resigned in turn 17, one pitch from turn 3 | 500, `KeyError: 40`, from May 2021 |
  | clean `main` at 66e80c00 | `e2e_m13b_save.py cpo` save, the CPO resigned, their network row removed and their hiring plan closed by hand | `KeyError: 3` in `pitch_out` |
- A Holiday could stop for a product ready to launch (playtest 8 asked for it).
- An owner of Pricing or Product launches could set a missing launch price.
- Repeat pay talks and poach offers for the same person still stop runs (playtest 8, bug 4).
- What next still lists searches that ended (playtest 8, bug 13).
- In the replay the company still shrank, and areas stayed vacant for years because nobody on staff qualified. The game now says so each time, but does not offer to hire a successor.
- A data centre outage can repeat every six months while nobody maintains it; it was the most common critical stop in the 15-year runs.
