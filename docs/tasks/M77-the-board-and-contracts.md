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

1. **Stream name.** The brief says stream `board`; sim-core already owns `board` (id 17, draws of the quarterly board), so the year's draws use a new stream `board_year` (id 83, ADR-0013). Rival release-fee answers use `poach` with a new tag (`RELEASE_KEY` 2), drawn only when a fee exists, so a contract without clauses plays as before.
2. **A published line and a true one.** The IPO line stays `ipo.board_min_confidence` (50). Each January draws a hidden `leniency` (0 to 4 points): the board may say yes a little under its line, never no at or above it. Screens show the published line and warn; they never forbid (the IPO button stays usable under the line, and the board's answer is the refusal with its reason).
3. **New votes.** An acquisition priced over 25% of the company's own value needs 40 confidence, and a secondary offering 40 (`board_room.decide`). Private funding rounds are not put to a vote: spec and §14 give them to the founder.
4. **Confidence judges growth against the lower** of the last round's expectation (§14.6) and the year's target, and moves with the year's expectations (3, 1 and 2 points for growth, money and the milestone; decision 14).
5. **Silence costs more than an honest no** (lapsed 4, refused 3), so ignoring the board is never the best answer.
6. **Clauses are for people already on staff** (renewal, raise, counter): a hire's and a poach's package stays salary and options, as §68.6. A non-compete longer than the law of the workplace is refused at the table; the law is read again in the month the person leaves (Washington from June 2027, Ontario from October 2021).
7. **Settling a retention talk badly** leaves the rival's approach open when a release fee is in force: the rival has to meet the fee first.
8. **Chemistry was not zero:** the true effect of typical teams was +0.2% to +2.1%, but the screen read every `neutral` pair as nothing and rounded to whole percents. `chemistry.span` 50 -> 30 and `chemistry.label_points.neutral` 0 -> 8; the ±10% bound is unchanged.
9. **Scripts** (`tst/balance/sensible.py`, rule 2): a sensible player answers the board: it seats the independent director, argues any other request once and otherwise refuses.
10. **Target 3's reading.** "A poached key person leaves on at most half as many seeds" is measured on one person per seed: the best-paid key person, approached at month 42. My first script counted a seed when any of its 8 to 21 approaches succeeded, which tests how many people were approached, not the clause (on seeds 5-8 it read 4 against 4 while 54 and 19 of 61 approaches succeeded). As ten seeds are few, the pooled share over every key person at four months must be at most half too.
11. **The scripted player and the milestone.** `m77.py`'s player launches in a new region in the years the board expects one, as someone reading the Board screen would; the shared scripts don't.

12. **Tests of earlier milestones changed, with their reasons:** `test_fundraising` expects 68.2 instead of 68 after a seed closes (the year's runway expectation is met, +1 on the target); `test_shown_chemistry_reads_the_relationship_label` uses two "good" values under the new span; `m12b.spec.ts` (c) waits for the launch request, as it also fails on a clean `main` on a slow machine (rule 5). `m65.spec.ts` (a) failed in nightly 52188707713 and on a clean `main` (66e80c00) here with the same error: `closeCards` waited until the test's end for a card on a page the flow had left; the helper now stops when the page changes. `m48.spec.ts` (a) plays three months to see a commitment kept; in the new timeline an event waits for an answer, so the flow answers it first, as a player would.
13. **What the Board screen shows:** "They expect" is the growth confidence is judged by (the lower of the round's and the year's), so it never contradicts the year's target.
14. **The year's expectations are worth less than first set (rule 2).** `board_room.expect.points` 4 / 3 / 3 -> 3 / 1 / 2. At 4 / 3 / 3, M51's T1 failed in nightly 52188707713: "the dynasty" was won on 9 of 10 seeds (band 3-8), because an heir's readiness reads the board's confidence. The money point is the smallest as §14.6 already scores the runway.
15. **A defect found on the way:** a board's first look counted what the company already had, so a scenario's starting product met "a product launch this year". Only what happens after the board first sits now counts (`board_year._reached`).
16. **Earlier guards that miss on seeds 1-10, or came close, read on both sides over seeds 1-40** (rules 2 to 4). This branch at `bda38e5b` (the merged engine; nightly 52295904213); `main` at 6564050f, or 66e80c00 for M46, M14 and M51:

    | Guard | Band | `main` 1-10 | M77 1-10 | `main` 11-40 | M77 11-40 | `main` 1-40 | M77 1-40 | Ruling |
    |---|---|---|---|---|---|---|---|---|
    | M10d.steady, staff lost to rivals a year | 0.5-1.5 | 0.558 | 0.446 | 0.479 | 0.528 | 0.558 | 0.528 | seed luck: each side misses one set, both meet it on 40 |
    | M11.T2, research pays | >= 1.10x | 1.046x | 1.087x | 1.148x | 1.128x | 1.115x | 1.110x | seed luck (rule 4) |
    | M13b.T5, first-mover lift | >= 7 of 10 seeds | 6 | 5 | 21 of 28 | 21 of 28 | 27 of 37 | 26 of 37 | `main` misses too (rule 3) |
    | M14 28.9 T4, savings | 0.15-0.35 | 0.337 | 0.422 | 0.416 | 0.394 | 0.387 | 0.402 | `main` misses on 30 seeds too (rule 3) |
    | M46, listed company's lift | >= +5% | +8.2% | +3.5% | +2.6% | +1.5% | +3.6% | +1.5% | `main` misses on 30 seeds too (rule 3) |
    | 25.9 T4, late price multiple | 25-45 | 26.2 | 26.8 | 25.5 | 25.6 | 25.2 | 26.2 | met after decision 21 |
    | 16.10 T1, events a month | 1.0-1.6 | 1.03 | 1.01 | 1.04 | 1.03 | 1.04 | 1.02 | met after decision 20 |
    | M51 T1, "the dynasty" won | 3-8 of 10 | 4 | 5 | 9 of 30 | 10 of 30 | 13 | 15 | met after decisions 14 and 20 |

    - `main`'s own nightly at a0695a9e (52288807776, with M78) is red on M11.T2 (1.046x) and on M13b's test (T3, judged before T5).
    - M46's readings are lower here on every set, so the pairs were tested: the lift is lower on 22 of 40 seeds, the median pair differs by 0.6 points, and a bootstrap puts the difference in medians between -7 and +3 points. On seeds 11-40 both sides reach +5% on 10 of 30. That is noise.
    - `main` meets M10d, M14 T4 and M46 on seeds 1-10, so carrying them is a judgement, as M76's decision 15 was. No band, bound or known-miss row changed. The nightly stays red on M10d, M11, M13b, M14 and M46 until the next balance milestone takes them.
    - The balance runner's research_heavy wins 6 of 10 (at most 6; `main` 5 at a0695a9e): met, at its limit.
17. **Migration 0079.** M76 merged first with 0077 and M78 with 0078, so this milestone's migration was renumbered before it was ever applied outside this branch.
18. **Two practice saves (rule 2, a script fix).** `pt-world` (M28) and `pt-boardroom` (M48) play one and seven years with nobody running a company that shrinks by 25% to 35% a year. Under §71 their boards ask for a CFO, get no answer and remove the founder (`pt-world` on `main` was already two of three months into removal). The tools keep directors at 40 or more in those months (`fixtures.calm_board`); the game's rule is unchanged. A scripted CFO was tried first and only just held (24.8 at the hand-over).
19. **M13's guidance runs (rule 2, a script fix).** 25.9 target 3 plays a listed company that promises too much every quarter for three years, to read its misses and its share price. On `main` all ten such games fall to 20 to 22 confidence, under the removal line of 25, and recover before the third month; under §71 they run 2 to 5 points lower and seed 5's founder was removed (nightly 52240668527). The script now keeps that board from voting (`fixtures.no_removal`; confidence itself is untouched). The other 19 games read exactly the same, and the target and its bands are unchanged.
20. **A board asks for at least 40% growth a year (rule 2).** `board_room.expect.growth_floor` 0.10 -> 0.40. A maturing company's target followed its own growth down to 10% a year, so its board stayed content for years (seed 1 of M6's script held 60 to 73 confidence where `main` falls to 46). That script's games then drew 14 "unhappy board" events in 40 games, not 273, and 16.10's event rate read 0.98 a month (at least 1.0; `main` 1.03). At 0.40, seeds 1-10 read 1.01 with 42 such events (`main` 66); 0.30 read 0.996, and changing `growth_fade` as well made no difference. The target still never asks more than the last round's expectation. "The dynasty" is won on 5 of 10 seeds (6 before).
21. **A company short of cash was marked down twice, and one script answered badly (rule 2).** 25.9 target 4 read 24.8 on seeds 11-40 (at least 25; `main` 25.5). Blitzscale runs out of cash around month 14 and lives on 14.7's bridge, which existing investors offer at 40 confidence; `main` holds 40 to 42 there, §71 took about 2 points, and 5 of 40 companies went bankrupt by month 17 (`main` 0). Two changes:
    - runway behind no longer counts in `E`, as 14.6's runway term (up to -30) already judges it; met, it still adds its point. A margin behind still counts;
    - blitzscale, which never opens a region, now accepts `delay_region` instead of refusing it for 3 points (`sensible.HOME_ONLY`).

    Bankruptcies are 2 of 40, and the target reads 26.8 / 25.6 / 26.2 on seeds 1-10 / 11-40 / 1-40 (`main` 26.2 / 25.5 / 25.2). Switching off requests, and chemistry's old span, showed that chemistry had no part in it.
22. **CI pins `uv` 0.14.0.** `check (shard 1/12)` failed on f714ad37 (job 161844851715) before any test: `setup-uv` had no version, asked GitHub for the latest, and the connection dropped. A failed check is never re-run, so the cause is fixed: every workflow names the version CI was already getting, and none asks.

### Readings (`python -m tst.balance.m77`, seeds 1-10, steady, 72 months)

| Target (§71.7) | Reading | Bound | |
| --- | --- | --- | --- |
| 1. No unexplained no | 0 of 710 refusals without a reason | 0 | met |
| 2. Meeting the year keeps the IPO open | 10 of 10 seeds (lowest confidence per seed 61 to 80) | >= 8 above 50 | met |
| 3. A release clause holds people | the key person leaves on 9 seeds without, 2 with; 153 and 41 of 171 approaches | at most half | met |
| 4. Chemistry shows | median team +1.6% at month 36 | not 0.0% | met |

**Playtest 8's refusal:** at 46 confidence (`e2e/m77.spec.ts` (b)) the refusal reads "the board will not approve an IPO below 50 confidence, and it is at 46: it expects growth of at least 120% a year, and it sees ... What would change its mind: ...".

## Follow-ups

- **Next balance milestone:** M10d.steady, M11.T2, M13b.T5, M14 T4 and M46's listed lift (decision 16). Ten-seed readings of these move by more than their margins; seeds 1-40 would settle them.
- **14.7's bridge is a knife edge:** a confidence of 40 decides whether a company that has run out of cash gets one, and `main`'s fast spenders sit at 40 to 42. Under §71, 2 of 40 blitzscale companies in 25.9's script miss it and go bankrupt (`main` 0).
- Playtest 8, card 11: "Commit to the figure" in a board meeting still records nothing. A commitment could become a request the board holds the player to (71.3).
- Clauses in a hire's or a poach's package, and a rival's own staff having release fees when the player poaches.
- A second product is the only way a one-product company meets a "launch" year; a major release could count.
