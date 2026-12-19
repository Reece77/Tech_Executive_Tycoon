# M69: Claude's playtest of v7.1.0 (read-mostly)

**Goal:** a first-hand playtest of v7.1.0 by a Claude session playing the game through its interface, as a player would, so v8's direction rests on play and not only on balance scripts. Reece has no time to play this month; this stands in for him until he does. **No game changes.**

**Script:** Playtest Log 7 (https://claude.ai/artifact/E2oidbep1EADnxMCUMhDDP), with its 13 cards. Practice saves come from `tools/e2e_*_save.py`, as the cards name them (`pt-rivals`, `pt-people`, `pt-talks`, `pt-telecom`, `pt-bank`, `pt-media`, `pt-1995`). · **Depends on:** `v7.1.0` · **Lane:** single, read-mostly, alongside review 12.

## Rules

- **Play, don't test.** Drive the running game (`make dev`) through the browser with Playwright, clicking and typing as a player would: no direct API calls to set up advantages, no database edits, no reading hidden values from the code to make choices. Read the code only to understand a bug you found.
- **Play each card for real time in the game:** at least the months its steps need, and three of them for several years, using Holiday or Continue until.
- **Judge as a player:** clarity, feel, tension, tedium and surprise, not only correctness. Where Reece's expertise matters (medical devices and pharma in clinical terms), say so and leave the verdict to him.
- **Commit nothing to `main`.** Work on branch `m69-playtest`.
- **Bugs** go in the report with steps to reproduce. Fixing them is a later milestone's job.

## Sub-tasks

1. **Setup:** start the game from `main` at `v7.1.0`, build the practice saves, and confirm each loads.
2. **Play every card** in the playtest log's order (the first five matter most): tutorial, navigation and search, rivals, people, poaching, the 2000 and 1995 starts, telecom, bank and currencies, media, conversations, the editor, a long run to the 2030s. For each card:
   - a verdict (works well, needs a fix, broken);
   - what you did;
   - what felt good;
   - what felt wrong or tedious;
   - one screenshot of the moment that best shows it (`docs/playtests/7/`).
3. **Across the game:** the five biggest problems a new player would hit, the five best moments, anything slow (any month over a second, or a screen over two seconds to load), and anything that broke.
4. **For v8:** rank the candidate directions by what play showed:
   - more Football Manager depth (scouting, universities as an academy, staff training, the board);
   - more of the world (countries with their own rules);
   - polish;
   - anything play suggests that the list misses.

   Give each a sentence of evidence from play.
5. **Report:**
   - `docs/playtests/playtest-7-claude.md`, with the verdicts, findings, bugs, rankings and screenshots;
   - the verdicts and a one-line note per card written into the playtest log's `verdicts` collection, prefixed "Claude:" so Reece's own notes can sit beside them later;
   - open a docs pull request with the report and screenshots (docs only), merge it with a merge commit once its checks pass on the first attempt, and report.

## Acceptance criteria

- [ ] Every card played through the interface, with a verdict and a screenshot.
- [ ] A ranked v8 recommendation with evidence from play.
- [ ] Bugs listed with steps to reproduce; no game code changed.
