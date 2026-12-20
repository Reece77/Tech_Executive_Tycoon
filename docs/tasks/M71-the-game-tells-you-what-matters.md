# M71: The game tells you what matters (v8, lane A)

**Goal:** the player is never surprised by something the game knew. Offers, risks and idle assets reach Needs you, What next and the stop rules. Warnings fire before a breach. The coach guides from where the player acts, and the interface's faults from playtest 7 are gone. This is playtest 7's first-ranked direction for v8.

**Findings:** `docs/reviews/review-12-consolidated.md` items **3, 13–20, 29 and 30**, with `docs/playtests/playtest-7-claude.md`'s bugs and card notes for steps to reproduce · **Rulings:** 8 · **Depends on:** `m70-done` · **Lane:** A, alongside M72 (B), M71r-A (C) and M71r-B (D)

## Lane

- Its own session, in its **own clone or worktree**, on its own branch from `main`.
- CLAUDE.md §9's decision rules apply. Never widen a band or bound; never re-run a failed check to get green.
- Every playtest bug fixed here first gets a test that reproduces it (ruling 8).
- **No fixed merge order:** the first ready merges first; the others merge `main` and re-run their guards.
- Branch: `m71-tell`.
- **Owns:**
  - the inbox, Needs you and What next rules;
  - the stop rules for Until needed and Holiday;
  - the warning events (capital, idle assets, unstaffed products, lapsing offers);
  - the tutorial coach and chapters' text (`tutorial.yaml`, `tst/sim/modes/tutorial.py`'s coaching only);
  - search and the palette;
  - the front end;
  - launch-gate wording and checks;
  - the editor's start and estimate;
  - capital-market views (rounds after listing, guidance, roadshow text).
- **Must not edit:** people, negotiation, M&A and the harness (M71r-A), world history data and start years (M72), workflows and guards (M71r-B).

## Sub-tasks (commit after each)

1. **Nothing lapses unseen** (item 3): every offer with an expiry (bridge loans, term sheets, deals, approaches) appears in Needs you from the month it arrives, with its deadline. Continue warns before letting one lapse. A test replays the 1995 garage's lapse (P1).
2. **Stop rules and warnings** (item 13). Until needed and Holiday stop, or raise a Needs you item, for:
   - a product with no team;
   - a network or facility idle for 3 months;
   - a capital ratio below its minimum (and a warning at minimum + 1 point);
   - cash below 3 months of costs;
   - headcount falling by a quarter while away.

   MAJOR events follow the inbox's stated rule (P25).
3. **The tutorial** (item 14):
   - the coach on every screen where the chapter's next step happens;
   - chapters playable alone, as the card says;
   - advice corrected (interests in offers, the reference price, Capital › Fundraising);
   - chapter 3's rival acts visibly and the chapter takes at least 18 months for a sensible script;
   - "Press Continue to play" uses the save's month.
4. **Launch gates and eras** (item 15):
   - one quality threshold, shown once;
   - a category not yet in its era can't be started, and says when it opens;
   - a line can launch first in any region where the company holds what it needs.
5. **Bank, currency, editor, capital markets and media in the interface** (items 16–19):
   - the partner-bank rule;
   - Currency always visible, and searchable;
   - the editor's estimate finishes or cancels, and Start says why it's disabled;
   - a custom game starts with progress shown, under a minute for The EV maker on a typical machine (profile it);
   - the start button names the real month;
   - no private rounds after listing, and one share count;
   - "no guidance given" rather than "Miss";
   - the roadshow's text filled;
   - overrule with a confirmation and the expected morale effect;
   - titles' audience formatted;
   - the streaming service's engagement fed by released titles (if the engine gives 0.00, report it to M71r-A rather than change the engine).
6. **Search and labels** (items 20, 29 and 30):
   - products and concepts searchable (currency, hedge, supplier, negotiation, and every Guide entry);
   - result kinds labelled once;
   - `/rivals` resolves;
   - inbox and event links to retired products go to a screen that shows them;
   - raw keys, `humanize()` labels, front-end arithmetic and local formatters replaced (A51–A56);
   - coverage shows MHz held;
   - P27's text faults fixed;
   - palette recents keyed by the save's id and cleared on delete.
7. **Close-out:**
   - re-play cards 1, 8, 9, 10, 12 and 13 of Playtest 7 through the interface (Playwright), and record each card's verdict after the fixes;
   - CHANGELOG;
   - merge with `Milestone-Tag: m71-done` and confirm the tag.

## Acceptance criteria

- [ ] Every playtest bug in items 3 and 13–20 has a reproducing test that now passes.
- [ ] No offer lapses, and no idle asset or breach runs past a stop rule, unseen.
- [ ] `make check`, `make check-timing`, `determinism` and CI `e2e` green on the first attempt; merged with `Milestone-Tag: m71-done`.

## Decisions made

## Follow-ups
