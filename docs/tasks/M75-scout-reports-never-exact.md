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

(filled in by the session)

## Follow-ups

(filled in by the session)
