# M75: A scout's report never becomes exact

**Goal:** however long a scout watches someone, their report shows a range, never a single number.

**Formulas:** §69.3, §69.9, §4 · **ADRs:** ADR-0007 · **Depends on:** `m73-done` (M73 owns `balance.yaml` and M70's target 2) · **Lane:** single, small

## Reece's decision (2026-12-26)

Asked after playtest 8 whether a scout's report should ever become exact: **"Never exact."**

The sizes below are defaults, not Reece's numbers.

## Context

- **What a player sees** (playtest 8, card 14): Rebecca Thompson's report on Kayla Thomas went from potential 83–200 to 130–173, then to **146** at 100% confidence.
- **Why:** `watch_month` (`tst/sim/talent/scouts.py`) shrinks each half-width every month with no minimum. Below `EXACT_HALF_WIDTH`, `displayed_range` (`tst/sim/people/formulas.py`) returns one rounded number on purpose.
- **Why it matters:** a scout with judgement of `talent.bias.free_from` (18) or more has no bias, so that number is the prospect's **true** potential or skill. CLAUDE.md §8 forbids showing it. A weaker scout's number is off by the bias, yet looks certain.
- **Own staff are different.** ADR-0007 says long-tenured employees converge to `min == max`. That stays.

## Out of scope

- Own employees' ranges, interviews, reference checks, and anything else using §4's reveal records.
- The scout's bias and the speed at which ranges narrow.
- The other scouting findings in playtest 8.

## Design (defaults)

1. **Two keys** in `balance.yaml`, under `talent.report`:
   - `min_hw_pa: 8` (potential points): 146 would read as a range about 16 wide;
   - `min_hw_skill: 1` (skill points): a 6 would read as a range 2 or 3 wide.
2. **Apply them when the range is read,** in `report_range`: use `max(hw, minimum)`. The stored half-width is untouched, so old saves are covered at once, with no migration.
3. **Confidence uses the same minimum,** so it stops at 88% with these defaults (`1 - 8 / 66`) and never reaches 100%. No separate cap.
4. **Don't change `displayed_range`:** own staff rely on its exact case.
5. **Validate at load:** both minimums must be at least `EXACT_HALF_WIDTH`, so no setting can bring exact reports back.

## Sub-tasks (commit after each)

1. **Docs:** §69.3 (the minimum and the confidence formula) and a clarification in ADR-0007: scouts' reports never reach `min == max`; own employees still do.
2. **Engine:** the keys, their validation, `report_range` and `confidence`.
3. **Tests:**
   - a Hypothesis property: for any judgement, true value, bias and 0 to 600 watched months, `min < max` for potential and every skill, including at both ends of each scale, and confidence stays below 100;
   - a scout with no bias: the range still contains the true value;
   - a report already below the minimum, as in an old save, reads as a range;
   - an own employee of long tenure still converges to `min == max`.
4. **Interface:** the Shortlist and Scouting screens show the range, with no hand-edited API client. Check any help text that says a report becomes exact or reaches 100%.
5. **Balance:** print M70's targets 1 and 2 before and after on seeds 1–10 and 11–40. They read report midpoints, so they can move. If one breaks, tune this brief's two keys first, then follow CLAUDE.md §9.
6. **Close-out:** CHANGELOG; merge with `Milestone-Tag: m75-done` and confirm the tag.

## Acceptance criteria

- [ ] No report shows `min == max` or 100% confidence, however long the watch: proved by the property test.
- [ ] A report already exact in an existing save reads as a range after the update, with no migration.
- [ ] Own employees' ranges behave as before.
- [ ] M70's targets 1 and 2 printed before and after, with no band widened.
- [ ] Golden snapshots and M30's state cache unchanged: stored state doesn't change. If either moves, find out why before re-recording.
- [ ] `make check`, `make check-timing`, `determinism` and CI `e2e` green on the first attempt; merged with `Milestone-Tag: m75-done`.

## Manual check

Open `pt-talent`, have a good scout watch someone for two years, and confirm that the report still shows ranges and a confidence below 100%.

## Decisions made

1. **The brief's defaults are kept:** `min_hw_pa` 8 and `min_hw_skill` 1. Nothing needed tuning.
2. **M70's targets 1 and 2, before and after** (`main` at `66e80c00`, m73-done; the T1 and T2 arms of `tst/balance/m70.py`). Every hire and every month is the same on all 40 seeds:

   | Seeds | T1 lift, `main` | T1 lift, M75 | T2 wrong, `main` | T2 wrong, M75 |
   | --- | --- | --- | --- | --- |
   | 1-10 (judged) | +16.6% (28 hires) | +16.6% | 36.2% of 47 months | 36.2% |
   | 11-40 | +14.2% (87 hires) | +14.2% | 24.1% of 141 months | 24.1% |

   Why: the arms watch for six months at most. A weak scout's potential half-width is still far above 8 by then, and a good scout's passes below it only in the sixth month. Seeds 11-40 are under both targets on `main` too, at the readings M73 recorded beside its `talent.bias` keys (rule 3: not this milestone's).
3. **`EXACT_HALF_WIDTH` moved** from `people/formulas.py` to `sim/scale.py`, because the balance schema needs it and `formulas.py` imports the schema. Same value, same rule.
4. **The hidden-value harness** moves a report's bias and offset together so its shown range stays the same; it now divides by the half-width the report is read with (`shown_hw`), as the engine does. The check is not loosened.
5. **M73 lowered `talent.bias.free_from` from 18 to 16** after this brief was written, so more scouts have no bias, and the leak this closes was wider than the brief says.
6. **Help text:** no text said a report becomes exact. The confidence and report glossary entries now say it never reaches 100% and stays a range.
7. **Manual check** (`pt-talent`, the judgement-16 scout, 29 months, seen on both screens): Kayla Thomas reads potential 136-153 at 88%, skills 2 or 3 wide.
8. **`main`'s first `e2e` run after the merge failed** (run 52206870446, shard 1, `m65.spec.ts` (a)), so
   `91633c5f` cannot be tagged and a second pull request carries `m75-done`. The cause is in the tests'
   helper, from M71, not in M75 (which touched no front-end file): `clickContinue` left a wait for the
   lapse question running for up to 30 s after each month. When a first-unlock card opened meanwhile,
   that wait and the flow's next action each ran `closeCards`' handler on the one card, and the second
   click never landed. `clickContinue` now looks for the question instead of leaving a wait behind. On
   a mock page that opens 25 cards after 40 months, 9 of 20 runs failed before and 0 of 20 after. No
   retry, longer limit or looser check (rule 5). M77 changes `closeCards` in the same file, not this.

## Follow-ups

None.
