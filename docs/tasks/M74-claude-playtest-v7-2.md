# M74: Claude's playtest of v7.2.0 (read-mostly)

**Goal:** check that playtest 7's problems are gone in v7.2.0, and find what to build next. It is a second, first-hand playtest by a Claude session playing through the interface, as M69 did. **No game changes.**

**Script:** M69's report (`docs/playtests/playtest-7-claude.md`), with its 13 cards and 27 bugs, plus four new cards for M70's talent pipeline: assign a scout; watch a shortlist for six months; take interns and offer graduate places; book training. · **Depends on:** `v7.2.0` · **Lane:** single, read-mostly, alongside M73.

## Rules

M69's rules hold:
- play through the interface with Playwright, as a player would, with no API set-ups, database edits or reading hidden values;
- judge as a player;
- commit nothing to `main` except the report.

Use realistic cash in practice saves (M69's follow-up: $20B of cash flattened tension).

## Sub-tasks

1. **Re-check every one of playtest 7's 27 bugs** in v7.2.0: fixed, still there, or changed (with steps if still there).
2. **Re-play the 13 cards**, with a verdict for each against M69's verdict.
3. **Play the talent pipeline:**
   - a scout's ranges narrow over months, and a weak scout misleads;
   - an intern becomes a graduate hire;
   - training raises skills;
   - rivals contest a prospect.

   Does it feel like Football Manager's scouting and academy?
4. **A full campaign:** one 2010 standard game played for at least 15 in-game years with Holiday and Continue until, noting every time the game stopped, and whether it should have.
5. **For v8's next round:** rank what play showed:
   - more Football Manager depth (the board, contract clauses, staff roles, chemistry);
   - more of the world;
   - polish;
   - anything else.

   Give each a sentence of evidence.
6. **Report:** `docs/playtests/playtest-8-claude.md` with verdicts, screenshots (`docs/playtests/8/`), the bug table and the ranking. Merge it as a docs pull request on the first green attempt, and report.

## Acceptance criteria

- [ ] Every playtest 7 bug re-checked; every card and the talent pipeline played through the interface.
- [ ] A 15-year campaign played, with its stops judged.
- [ ] A ranked recommendation with evidence; no game code changed.
