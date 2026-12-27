# M77: The board and contracts (v8 round 4, lane B)

**Goal:** the board behaves like a Football Manager board: it says what it expects, warns before it refuses, and makes requests the player can answer. Contracts get clauses, so a poaching threat has answers other than a raise. Chemistry shows its effect.

**Evidence:** `docs/playtests/playtest-8-claude.md`, ranked item 2:
- the board refused an IPO at 46 confidence with $539M in cash and never said what it wanted;
- poach offers came for one person three months running, with only a raise to answer them;
- chemistry read "neutral 0%" for two and a half years.

**Builds on:**
- the board and confidence (`tst/sim/finance/board.py`, `tst/sim/org/executives.py`);
- M48's board meetings (formulas §59);
- M63's contracts and contract talks (§68, ADR-0023);
- M62's poaching appetite;
- M63's chemistry.

**Depends on:** `m73-done` · **Lane:** B, alongside M76 and M78.

## Design (defaults; write formulas §71 from this as sub-task 1)

1. **Board expectations:**
   - each January the board sets **expectations** for the year from the company's stage, investors and recent results: growth, margin or burn, a milestone (launch, region, IPO readiness);
   - they are shown on the Board screen with progress, like Football Manager's board expectations;
   - confidence moves with progress against them, not only results;
   - before confidence falls below a decision line (an IPO, a large deal, the CEO's job), the board **warns**, naming what would change its mind.
2. **Board requests:** the board can make one request at a time (cut burn by a share, hire a CFO, add an independent director, delay a region). Accepting, negotiating (M48's meeting moves) or refusing each moves confidence, and refusal is remembered. The player can also **ask the board** for things (a budget, an acquisition mandate, an IPO window), answered from expectations and confidence, with the reason shown.
3. **Why the IPO was refused:** an IPO, a large acquisition or a capital raise refused by the board always shows the expectation it missed and the confidence it needed.
4. **Contract clauses,** negotiated in M63's contract talks:
   - a **release clause** (a rival can buy the person out at the figure, and the player is paid);
   - a **loyalty bonus** (paid at the end of the term);
   - a **non-compete** (by region and months, where the law allows: none in California, per region data);
   - **equity vesting** (a cliff and schedule);
   - a **notice period**.

   Clauses change poaching: a rival must meet a release clause, or the player can match. A non-compete delays the person's start at the rival. Vesting raises loyalty until the cliff.
5. **Chemistry shows its effect:** each team's chemistry shows the output change it causes now (±%), the pairs driving it, and a predicted change for a hire or move. If chemistry truly sits at 0 for most teams, retune `chemistry.*` so typical teams show −3% to +5% (formulas §68.9's bound stays ±10%).
6. **Hidden values:** the board's true decision lines, a person's true acceptance of clauses, and chemistry's true pair values stay hidden. The generic harness (review 12 ruling 2) covers every new field.
7. **Stream:** `board` (83): `(0, company id, year)` expectations; `(1, company id, month)` a request.

## Lane

- Its own session, in its **own clone or worktree**, on branch `m77-board` from `main`.
- **Owns:**
  - `tst/sim/finance/board.py` and the board's expectations and requests;
  - M48's board meeting moves for requests;
  - `tst/sim/people/contracts.py`'s clauses, the contract talk's clause moves;
  - poaching's clause rules;
  - chemistry's display and keys;
  - the Board, contract and team screens;
  - formulas §71, `tst/balance/m77.py`.
- **Must not edit:** M76's automation and alert files, or M78's industry entry files.
- CLAUDE.md §9's rules apply; no re-runs to green.

## Sub-tasks (commit after each)

1. **Formulas §71,** keys, stream `board`, migration, data dictionary; non-compete law by region (sourced).
2. **Board expectations and warnings.**
3. **Board requests, and asking the board.**
4. **Contract clauses** in talks, and their effect on poaching.
5. **Chemistry made visible** (and tuned if flat).
6. **Screens and the harness:** every new hidden field covered and shown to fail on a planted leak.
7. **Targets** (formulas §71.7, printed):
   - **the board explains itself:** every refusal shows its reason;
   - **expectations matter:** a sensible player meeting the year's expectations keeps confidence above the IPO line on at least 8 of 10 seeds;
   - **clauses answer poaching:** with a release clause set at 1.5× pay, a poached key person leaves on at most half as many seeds as without;
   - **chemistry is felt:** the median team shows a non-zero effect by year 3;
   - every earlier guard holds.
8. **Close-out:**
   - **Playwright:** read the year's expectations; get a board warning before an IPO and see its reason; add a release clause in a renewal and see a rival's approach meet it;
   - re-play playtest 8's board, poach and people cards;
   - CHANGELOG;
   - merge with `Milestone-Tag: m77-done` and confirm the tag.

## Acceptance criteria

- [ ] No board refusal without a stated reason; playtest 8's IPO refusal reproduced, then explained.
- [ ] §71.7's targets printed and met; the generic harness covers every new hidden field.
- [ ] `make check`, `make check-timing`, `determinism` and CI `e2e` green on the first attempt; merged with `Milestone-Tag: m77-done`.

## Decisions made

## Follow-ups
