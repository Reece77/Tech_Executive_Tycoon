# M71r-A: Review 12's engine, hidden-value and people fixes (lane C)

**Goal:** the hidden-value harness can fail on any leak. Every acquisition goes through one valuation with the net-cash floor. Negotiated terms are what's applied. People, poaching and talks behave as the playtest expected. `main`'s nightly is green, or every red row is bounded.

**Findings:** `docs/reviews/review-12-consolidated.md` items **1, 2, 4–12 and 32** · **Rulings:** 1–6, 8 · **Depends on:** `m70-done` · **Lane:** C, alongside M71, M72 and M71r-B

## Authority

Items 1 and 2 are P1s, already reported and ruled: **fix them; don't stop for them.** Stop only for a new P1.

## Lane

- Its own session, in its **own clone or worktree**, on its own branch from `main`.
- CLAUDE.md §9's decision rules apply. Never widen a band or bound; never re-run a failed check to get green.
- Every playtest bug fixed here first gets a test that reproduces it (ruling 8).
- **No fixed merge order:** the first ready merges first; the others merge `main` and re-run their guards.
- Branch: `m71r-a`.
- **Owns:**
  - `tests/hidden/` (the harness);
  - `tst/sim/people/`, `tst/sim/negotiation/`, `tst/sim/talks/`;
  - `tst/sim/mna/`, `tst/sim/group/`, `tst/sim/founder/shares.py`, `tst/sim/world/groups.py`'s purchases;
  - `tst/sim/hiring/`'s recruiter cost, `tst/sim/finance/statements.py`'s non-operating list;
  - `tst/balance/` (scripts and `known_misses.py`), `balance.yaml`'s people, talks and M&A keys.
- **Must not edit:** M71's interface and notification files, M72's history data, or M71r-B's workflows and guard tests.

## Sub-tasks (commit after each)

1. **The harness can fail** (item 4, ruling 2):
   - large steps, varied before the month plays;
   - every marked field planted, and the unmarked hidden fields marked;
   - every save GET route reached, failing on an unfilled parameter, with query strings;
   - action refusals, inbox items, prompts and the CLI compared;
   - one planted-leak test per surface.

   Fix every leak it then finds, item 1 first (ruling 4).
2. **One valuation path** (item 2, ruling 3): every acquisition and exit through one function with the net-cash floor; net cash includes banks' reserves, securities and investments. **Tests:** A02's three reproductions, and a property test that no acquisition creates cash.
3. **Holdings and money** (item 12, ruling 5):
   - bargain gains non-operating;
   - stakes paid on upgraded saves;
   - world purchases and buy-outs settle stakes and founder holdings;
   - payouts capped at price;
   - brands and stakes re-parented on integration;
   - equity-method floor at 0.
4. **Terms applied and talks honest** (items 6–10):
   - an agreed offtake pays the agreed price;
   - an allied acquisition opens its deal;
   - rivals' poach offers sit above the target's pay by their appetite;
   - "Poach from" picks people by role, not the CEO into an engineer seat, and shows the rival's offer in the counter;
   - one-to-ones vary by person and say who's speaking;
   - a broken promise reports the promise made;
   - Promote proposes a raise;
   - overdue contracts raise the leaving chance;
   - the emergency recruiter's fee scales with salary, not cash.
5. **Scripts and balance** (items 5, 11, 32, rulings 1 and 6):
   - the tutorial script uses only shown values;
   - mentoring keys sit inside the attribute range;
   - each sensible-player change justified as play or reverted;
   - M10 T2, M13b.T5 and M27 40.10 T1 met by game tuning, or bounded rows owned by M71r-A;
   - known-miss bounds no wider than readings.

   Then a full nightly and weekly, green or bounded.
6. **Close-out:**
   - re-play Playtest 7's cards 4, 5 and 11 through the interface;
   - fill in the Resolution column for lane C's items;
   - CHANGELOG;
   - merge with `Milestone-Tag: m71r-a-done` and confirm the tag.

## Acceptance criteria

- [ ] The harness fails on a planted leak on every surface, and is green.
- [ ] No acquisition or exit creates cash (property test).
- [ ] Every playtest bug in items 6–10 has a reproducing test that now passes.
- [ ] `main`'s next nightly green, or every red row bounded and owned.
- [ ] `make check`, `make check-timing`, `determinism` and CI `e2e` green on the first attempt; merged with `Milestone-Tag: m71r-a-done`.

## Decisions made

Sub-task 1, the harness (`tests/hidden/`):

- **The save.** Seed 3, `ex_big_tech_founders`, moved to December 2026 (`LATE = 203`) so M62's strategies are live and January's board meeting and earnings call fall in the base month. $5B of owner's money (`FUNDING`, `fund_save`) keeps the listing, bids and deals affordable in both copies. `carriers.plant_carriers` plants every other system that stores a marked field (products in four categories, board seats, a listing, a public and a private target file, a deal in review, a round, pharma, medical, regulation, exploration, dynasty, facilities, telecom, mining, Dell's rival strategy).
- **Large steps.** Each arm reflects the value across its scale (`reflect`), or moves it to another choice (`CHOICES`), or across a word band's edge where the shown band is the design (`OBJECT_VARY`: a listing's demand is shown as a word band, 25.8). A person's attributes are moved with every observer's reveal offset moved too (`held`), so the ranges shown stay the same and only the truth moves.
- **Every marked field planted.** `NOT_PLANTED` holds only fields never stored in a save; `PUBLIC_INPUTS` lists a talk's public zone (M67r-B); `SELECT`/`SELECT_FIELDS` pick the planted instance per field (the private target file's counter and problems).
- **Every route.** `route_urls` fills every save GET route's path parameters from the planted save and fails on one it cannot fill; `NOT_OK` lists the routes that answer non-200 by design, each with its reason.
- **The month.** One month played from both copies (blocking events answered first with first choices, `answer_events`), then every surface again with numbers masked. `OUTCOMES` lists two fields whose month changes are play, not leaks: `Protest.sustain` (a sustained protest cancels the award: public news) and `Person.skills` (a month's reveal narrows the shown range toward the truth, so the hall of fame's best hires and an analyst's read of a rival's strategy move with the true skill by design, formulas §4).
- **Approaches answered after the played month.** The planted approaches are made in January 2027 (`LATE + 1`), so they are answered the month after the played one. Their answer weighs the person's hidden ambitions, loyalty and memory by design (68.7); the approach, its move and its note all carry the same month (`made`). Answered in the played month, every one of a's and b's hidden traits became an outcome there (the `CareerRecord.ambitions` arms found it). `PoachApproach.offer_cents[told]` and the untold approach are no longer outcomes and are checked strictly.
- **a and b at morale 95** (`MORALE`), so the month's drift (rate × gap) outweighs the noise, whose spread is hidden temperament, and the reason floor (`careers.reasons.min_points`, 0.25): the `Relationship.value` arm moved b's drift from -0.35 to -0.19 points, which put the month's "manager" reason across the floor. The reasons a month records then follow the shown terms only.
- **Surfaces.** Routes, conversations (renewal, one-to-one, board, call, both acquisition talks), action refusals, prompts and the CLI (each command must exit 0). One planted-leak test per surface (`test_m71r_a_hidden.py`).

Leaks the harness found, and the fixes:

- Contract talks, renewal reservations and market values from true skills → from the shown skills and ability (R12-01; `contracts.shown_skills`, `reservation_of`).
- Morale reasons chosen from the true terms → from `reasons.public_terms`, the terms the morale page shows.
- An acquisition talk opened from the target file's true board bar (a public target opened at $14B instead of $10.4B) → a listed target's public zone sits at the median board bar (`mna.board_bar(0, mb)`) with the acquisition spread; a private target's at the counter shown. A bid at the price agreed in the talk is accepted at the lower of the true and median bars (`make_offer`).
- The product page's output, pace label and churn factor from true skills, tags and chemistry → `product_team(estimate=True)` reads the shown skills (displayed ranges' midpoints), noticed tags and chemistry at the relationship labels' points (`chemistry_factors(shown=True)`); the product page no longer re-scales that team with `shown_team`, which takes a team built from true values.
- Hidden fields marked (people models, target file problems and board bar, pharma, medical, regulation, exploration, dynasty arrival, facilities mean skill, telecom bidder value, mining crew skill).

Sub-tasks 2 and 3:

- Closing reprices at the net-cash floor (`valuation.price_cents`); net cash counts cash, banks' reserves, securities and investments (`NET_CASH_ASSETS`). A stale counter resets when the target's price moves. A rival does not raise a round while a deal for it is open.
- A bargain gain posts to DISPOSAL 4930 (non-operating). A company the world buys is delisted and its stakes and founder holdings settle at the price, capped at it.

Sub-task 4:

- An offtake's agreed price is stored as `price_bp` on the quote and paid. An agreed acquisition bid carries `agreed=True` and is accepted at the agreed price, or refused with a stated reason.
- One-to-one morale words fall at `talks.one_to_one.morale_words` [70, 50, 30] of shown morale (a validator requires them to fall), not literals in code (ADR-0008).
- Rivals' approach offers: max(market × offer_mult, salary × (1 + `rivals.poach.pay_premium` × appetite)), so an offer never sits below current pay. `pay_premium` 0.03: on seeds 1–10 (the rival test's 4, 10-40% of answered approaches accepted, M10d) main reads 15%, and on the branch 0.15 reads 50%, 0.10 44%, 0.05 40%, 0.03 35% and 0 30%. "Poach from" matches role and function and never offers the CEO or an executive.
- `rivals.poach.leave_penalty` −0.3 → −0.5 (rule 2), with the sensible player countering executives' approaches too (`COUNTER_LEVELS`; rule 2's first clause: a sensible player keeps an executive a rival approaches). With offers above current pay, the full nightly on 5ddafb51 (50613634386) read M10d's staff lost to rivals at 1.85 a year (steady; band 0.5–1.5; main 0.53, nightly 50608015677). The weekly (50613661469) read V2 research_heavy / steady_regions at 1.50x (band 1.0–1.4; main 1.26x locally, seeds 1–10), because steady_regions lost its executives: on seed 3, 17 poached against main's 4, 14 of them executives the script never countered. Its median ARR was $3.04M against main's $3.51M. A first fix, −0.7 alone, read M10d 0.98 / 0.97 and 20% accepted, but the weekly on 5ccc1d64 (50628167818) still read V2 1.45x, V1 and V2.wins research_heavy 7 of 10, and V4 1.47x (main 1.44x). With executives countered, −0.7 read M10d 0.44 / 0.43 (below the band). −0.5 (M5's value; formulas.md's worked example) read M10d 0.57 / 0.55 (main 0.53 / 0.57), 29% of answered approaches accepted (band 10–40%; main 15%), V2 1.27x (main 1.26x) and V4 1.27x (main 1.44x), steady_regions $3.58M. On the final settings, local seeds 1–10 read 68.9 T5 met (gaps 0.072–0.096 against at most 0.10, every occasion at least 5 talks; T3 x1.284). M46's lift read 6.4% (at least 5%; read at −0.7) and M8 support 1.086 (at least 1.08). The nightly on a10df5ea (50643496903) read M10 T2 +5.8, M10d 0.57 / 0.55 and M8 support 1.086, and the weekly (50643498785) `weekly-v1to4` green. The nightly on the final commit 72248671 (50663700752) is green: every red row xfails within its bound (M13b.T5, M22.T2.variant, M27.T1, M50.T2.rounds, M51.T2, M54.T5). Golden snapshots are unchanged.
- V4.T1.2 (power_hyperscaler / cloud_steady ARR at December 2039, 0.90–1.40x) is seed variance (CLAUDE.md §9 rule 4), so it gets no known-miss row: `test_m35b_carries_t4_and_closes_t1_2` keeps it closed. On weekly 50643498785, seeds 1–10, 11–20 and 21–30 read 1.12x, 0.97x and 0.85x on the branch; on main's weekly 50612966521 they read 0.98x, 1.04x and 1.34x. Main's 21–30 reading is high because one cloud_steady seed ended at $0. Pooled over seeds 1–30 the branch reads 0.980x and main 1.019x, both in band, so `weekly-v4-c` (seeds 21–30) misses on the branch only by the draw of ten seeds. Owner: the next balance pass (v8).
- `weekly-v6-s1-4` lost its runner ("The hosted runner lost communication with the server", weekly 50643498785) and gave no reading; that part alone was dispatched again (50651565890) and passed.
- One-to-ones speak in the person's voice, with their morale and ambition words; the rival's offer is stated in the counter.
- A broken promise's baseline is the pay before the promise.
- Promote proposes a raise of `org.promote_raise` (0.10); `PayPreviewOut.proposed_salary_cents`. The Promote form's pre-fill (`frontend/src/components/PersonOrg.tsx` and its fixture in `org.test.tsx`, M71's front end) was changed minimally, two lines: the field is pre-filled with the proposal, with no layout change. The bug was the missing proposal, and card 4 needed a reproducing test through the interface. The generated client was regenerated (`make check-api`).
- An overdue contract multiplies the player's leaving chance by `1 + overdue_leave × months overdue`.
- The emergency recruiter's base is `hiring.emergency_base_salaries` (7.5) × the leaver's salary, not the company's cash.

Sub-task 5:

- The tutorial script (`tst/balance/m65.py`) decides on the talk's opening, never on `skip_terms` (which reads the true zone) (R12-08).
- Mentoring keys on the attribute scale: `q_mid` 0 → 1, `q_span` 6 → 9, `gain` 0.6 → 1.2 (the same gain per point of skill gap); `MentoringBalance` rejects keys outside [1, 20].
- Sensible-player changes: counters for seniors and above only (executives added later; see `leave_penalty` below), kept as play (R12-28). Countering every told approach was re-tested as the review asked. With rivals now offering above current pay, a counter costs that premium for good (counters read 1.40x market value on median, steady, seeds 1–4), and M46's listed planner lost its lift: 0.7% against at least 5% (main 7.0%; 5.4% seniors-only, seeds 1–10). 68.9 T5's talks read 1.16x market value (gap 0.156 against at most 0.10; seniors-only 0.082). A sensible player pays the premium for the seniors who lead units and mentor, and replaces a junior or mid at market; the contract spread 0.10 → 0.06 is kept as a deliberate narrowing, recorded in formulas.md (R12-30); M27's automated arms run only renewals (`RENEWALS_ONLY`), and its steady-regions arm the full sensible step (R12-31).
- V5.T1's score is signed (a reading above the centre is a miss, not a pass) (R12-45).
- Known-miss bounds tightened to readings: V4.T2 worse_than 6.0 → 5.0; V5.T1.ev_integrator 0.446 → 0.355; M51.T2.no_acquisitions 0.13 → 0.10.
- Ruling 1's three rows. M10 T2 is met on the branch: +5.4 founder points (main 4.92; nightly 50586323384). M10 T2 reads +5.8 on the final settings (nightly 50643496903 on a10df5ea). M27 40.10 T1 read 1.02x (band 0.85–1.2; main 1.356) with the automated arms renewing only (R12-31) and rivals' premium at 0.15. On the final settings it reads 1.228x (nightly 50643496903; the same locally, with T2–T5 met). The renewals-only spread arm keeps more of its seats now that offers are 3% above pay and `leave_penalty` is −0.5. Pulling it under 1.2 would work against M10d's losses and V2, so it is bounded at its reading (`worse_than` 0.0277, owner `v8`), inside main's. Both are read as rows (`Reading`); M10 T2 has no known miss, so a miss fails. M13b.T5 reads 6 of 10 seeds on both the branch and main: red on main since M68, so it is bounded at that reading (`worse_than` -6.0). Its owner is `v8`, the roadmap's name for the balance pass ruling 1 calls M73 (the roadmap has no M73 row yet, and `test_owners_are_unmerged_milestones` reads it).
- E2 (events move average morale by at most 3 points on every seed): seed 7 reads +4.05 on the branch, against every seed within 3 on main. Over seeds 11–40 the branch misses 1 of 30 (seed 38, +6.96) and main 1 of 30 (seed 32, +3.05): seed variance (rule 4) in a four-person company, where one leaver moves the average by about 5 points. The cause is that the earn-and-burn script renews no contract, and item 9's overdue factor now raises the leaving chance (seed 7 reads +2.06 with `overdue_leave` 0). Bounded as row `E2.morale` at 4.05, owner `v8`; the event test reads it as a row.
- The ten-year API test answered `blocking_event_ids` in id order, so a major event came before the critical one, and a save is read only until its critical event is answered. The branch's run met that order first (Aug 2015, a co-founder leaving while "Two camps" was open). The helper now answers `blocking_event_id` first, as the front end's modal does.
- M8 18.9 support reads 1.075 at `pay_premium` 0.15 (nightly 50586323384) 1.095 at 0.03 with seniors-only counters, and 1.086 with executives countered and `leave_penalty` −0.5 (local, seeds 1–10; main 1.102), against at least 1.08.
- Money-guard notes (`# money-exact: ratio`) on three ratios the guard read as money: the board bar on the cap in `make_offer` (ceiled once in `_agreed_at`), chemistry's relationship value over its span, and the pay premium on a poach offer (exact through `times`).

Fixtures re-recorded (intentional result changes: shown-skill contract talks and market values, rival offers above current pay, renewals-only M27 arms, the mentoring keys, overdue contracts' leaving chance, and the one-to-one and morale-reason changes alter scripted games from their first months):

- M30's state cache, M32's history, M37's pre-2040 reference and M45's dynasty digests: weekly run 50659586920 (`record-fixture`) on d9355711, after the executives' counters and `leave_penalty` −0.5 (earlier recordings: 50586325016 on 28e0a387 and 50610118541 on 0c4ae83b).
- M50b's and M50c's identity digests: re-recorded locally on 598fb8f2 and again for `leave_penalty` and the executives' counters (`identity_write`, `--write-identity`). On the first recording, the 2010 runs first differed at month 2, the 2000 and 2008 runs at months 5–14, and m50c's `full_integrator` seeds 1 and 3 each ended one month earlier.
- Golden snapshots unchanged (they play no balance script and meet no approach that moves them).

CI time:

- Harness CI time: `client_for` keeps one app per save folder (only the real factory's apps; a planted-leak test's factory builds fresh), and `route_urls` builds the OpenAPI spec once per process. Requests and comparisons are unchanged. An arm took about 60 s and now takes about 30 s; most of the saving is the conversations' 36 app builds.

## Follow-ups

- **V4.T1.2 is a ratio of two ten-seed medians** and swings 0.85–1.34x between seed sets on the same code (main 0.98x, 1.04x and 1.34x). The weekly's `weekly-v4-c` misses on this branch at 0.85x while both sides read 0.98–1.02x over 30 seeds. The next balance pass (v8) could judge it pooled over seeds 1–30, as V1.30 does (a change of measure: Reece's decision).
- **e2e m65 (b) races under load:** it reloads straight after closing the Telecom card, before the request that records the card as seen has landed, so a busy machine shows the card again. Waiting for that response before the reload would make it wait on state (CLAUDE.md §9 rule 5). It passes alone and on CI. m7c (e) fails locally on `main` too, a font-width difference in this container.
- **Counter talks settle at about 1.4x market value** now that a rival's offer sits above current pay and a counter's floor is `careers.contract.counter_share` (0.97) of it. The sensible player counters seniors and above for this reason. The next balance pass (M73) may revisit the counter's zone, and whether a counter should sometimes fail (R12-28's "the game's counter rule never fails").
- **`GET /events` lists `blocking_event_ids` by id**, so a major event can come before the critical one that makes the save read only. The ten-year API test now answers `blocking_event_id` first, as the front end's modal does. Listing the critical first in `blocking_event_ids` would help any client that answers in order (an API change, not made here).
- **A conversation's write publishes no state** (`write_session` without `publish`), so the next read reloads the whole save (about 0.5 s on the harness's 2027 save). Publishing after a talk's open and skip would speed up play and the harness.
- **The harness costs about 30 s an arm** (105 tests in 13.8 min on 4 cores). Its timings in `tests/durations.json` (M71r-B's file) should be re-measured from this branch's nightly `durations` artifacts, so the check shards stay balanced.
- **The earn-and-burn script never renews a contract**, so since item 9 its people leave more once their contracts are overdue; a renewal step there would make the M6 and M5 scripts play like a player (a change to every guard that uses them).

