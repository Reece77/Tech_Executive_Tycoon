# Review 12 and playtest 7, consolidated (product manager, 2026-12-19)

Three independent sources on `main` at v7.1.0 (`47e366d9`; code unchanged through `2df3c38`):

- **Review 12 (Fable, run A):** `review-12.md`, 58 findings (2 P1, 25 P2, 31 P3). Ids `A01`–`A58` are its `R12-01`–`R12-58`.
- **Review 12 (Fable, run B):** `review-12-b.md`, 17 findings (9 P2, 8 P3). Ids `B01`–`B17`.
- **Claude's playtest 7 (M69):** `docs/playtests/playtest-7-claude.md`, 13 cards and 27 bugs. Ids `P1`–`P27` are its bug numbers; `Pc<n>` is card *n*'s notes.

Codex review 12 did not run; Reece's call (2026-12-19) was not to wait for it.

**What both runs and the playtest agree on:**

- The generic hidden-value harness exists, but can't fail on most leaks: it compares before the month plays, with 0.1% steps, and silently skips routes and fields (A03–A07, B01–B04, B16).
- `main`'s nightly has been red since M68 by decision, with no bounds (A21, B07).
- Early start years list companies that don't exist yet (B08, P12, Pc6).
- Review 11 #21 (skipped nightlies read success) and #38 (overdue contracts) are still open (A09, A20, B05, B06).

**Found sound:** M56 identical; money exact where it posts; the IPO sequence is the best play in the game (Pc7); navigation, rivals' price wars and the bank read clearly (Pc2, Pc3, Pc9).

Four fix lanes:

| Lane | Milestone | Owns |
| --- | --- | --- |
| A | **M71, the game tells you what matters** | Notifications, stop rules, warnings, the coach, search, the interface's faults from play |
| B | **M72, a believable world** | Start years, rivals' existence and size, the bust, wages over time, negative-turn bugs |
| C | **M71r-A, review 12's engine, hidden-value and people fixes** | Hidden values, the harness, money, people and talks behaviour, the nightly's red balance rows |
| D | **M71r-B, review 12's guards and CI** | Workflows, shard and timing guards, test guards that can't fail, docs drift |

## Findings

| # | Sev | Sources | Finding | Lane |
| --- | --- | --- | --- | --- |
| 1 | P1 | A01 | A contract talk's shown numbers move with the employee's true skills (`market_value` uses true current ability) | C |
| 2 | P1 | A02, A41, A42 | Acquisitions still create cash on some paths. The net-cash floor is checked only for a priced deal; rival startup purchases and the player's own exit have none, and net cash omits a bank's reserves and securities | C |
| 3 | P1 | P1 | An offer (bridge, seed term sheets) lapses without reaching Needs you or What next; the 1995 garage went bankrupt from it | A |
| 4 | P2 | A03–A07, B01–B04, B16 | The harness can't fail on month-end leaks, rounded or banded leaks, 22 unplanted fields, 11 dropped routes or any query; several hidden fields are unmarked; only one surface has a planted-leak test | C |
| 5 | P2 | A21, B07, A28, A30, A31 | `main`'s nightly red since M68 by decision (M10 T2 4.92 against at least 5; M13b.T5; M27 40.10 T1 1.356 against at most 1.2). Sensible-player changes that fit a band (counter seniors only; `careers.contract.spread` 0.10 → 0.06; M27 arms running the sensible step) | C |
| 6 | P2 | P3, A13 | Negotiated prices not applied: an agreed offtake pays the quote; an allied acquisition says "agreed" and opens no deal | C |
| 7 | P2 | P5, P6, Pc5 | Poaching: rivals' offers are below the target's current pay, so they never land; "Poach from" hires a rival's CEO as an engineer; the counter talk never shows the rival's offer | C |
| 8 | P2 | P7, P8, P9, Pc4 | People. One-to-ones are canned, with the speakers swapped. A broken promise reports a different amount and date. Promote opens a raise dialog pre-filled with a 10% cut | C |
| 9 | P2 | A09, B05 | Review 11 #38 unfinished: an overdue contract never raises the leaving chance (`overdue_leave_factor` has no caller) | C |
| 10 | P2 | P4 | The emergency recruiter's cost scales with company cash ($761M) | C |
| 11 | P2 | A08, A17 | The tutorial's acquisition script reads a hidden median; mentoring keys degenerate (`q_mid` 0 below the attribute floor) and the script reads `q_mid` | C |
| 12 | P2 | A10, A11, A12, A38, A39, A40, A44 | Money and holdings. Bargain gains booked as operating revenue. Upgraded saves write off stakes they should pay. World group purchases and buy-outs leave stakes and founder holdings open. Payouts are not capped at the price. Integration leaves brands and stakes on the dead parent. Equity-method losses go below 0 | C |
| 13 | P2 | P2, P14, P25, Pc8, Pc13 | Stop rules and warnings. Until needed and Holiday run on through an unstaffed product, an idle network or a capital breach. A MAJOR event blocks Continue against the inbox's rule. Holiday shrank a company from 16 to 4 people with nothing flagged | A |
| 14 | P2 | Pc1, P13 | The tutorial. The coach shows only on Overview. Chapter 3 is locked though it should play alone. Its advice misleads three times; chapter 3 is too easy and its rival never acts. "Press Continue to play January 2010" on any save | A |
| 15 | P2 | P11, P19, Pc8 | Launch gates disagree (quality 25 against 30); every category can be started in any year with the era warning only at launch; a line must launch at home before the region its spectrum is in | A |
| 16 | P2 | P15, P16, Pc9 | Bank and currency. A partner bank is offered after a charter application but then refused. The Currency tab is hidden until foreign revenue exists, and search can't find it | A |
| 17 | P2 | P17, P18 | The editor: the difficulty estimate never finishes and silently disables Start; a custom game takes about 6 minutes to start with only a spinner | A |
| 18 | P2 | P10, P20, P21, P22 | Starts and capital markets in the interface. "Start in January 2010" for any start year. After listing, Series A and SAFE stay on offer, and the dividend share count differs. Every quarter reads "Miss" with no guidance. The roadshow summary shows placeholders | A |
| 19 | P2 | P23, P24, Pc10 | Media: overrule has no confirmation or explanation; released titles show raw floats; engagement stays 0.00, and the series looks unconnected to the service | A |
| 20 | P2 | Pc2, A57 | Search misses products and concepts (currency, hedge, supplier); results read "Rival · Rival"; `/rivals` is not found; inbox links to retired products | A |
| 21 | P2 | B08, P12, Pc6 | Early starts list companies not yet founded (Facebook, Google, Tesla in 1995–2000); Microsoft has 8 staff in 2000; first-round investors appear in 2001 | B |
| 22 | P2 | Pc6, Pc7 | The dot-com bust never bites: in August 2001 four of four firms offered on $12k ARR | B |
| 23 | P2 | Pc13 | Wages and long-run believability: a senior engineer's market rate unchanged 2010–2019; SAP with 2 staff in 2026; Facebook pushing OpenAI in 2031 | B |
| 24 | P2 | A15, A16, A17, A37, A32, B14 | Negative-turn and early-start bugs. No medical study before December 2009. Products show January 2010's features before 2010. The Power screen prints "undefined". A recall at turn −3 keeps shipping. Negative turns collide with `people_gen` streams. Entrants are keyed by list position | B |
| 25 | P2 | A49, B09, A14 | M50c's targets only printed (no test, no row); the Linux/Windows job plays only 2010 starts to 2019 | B |
| 26 | P2 | A20, B06, A19, B10, A50 | CI. A skipped nightly reads success (review 11 #21). `tag-milestone` and the release gate accept any attempt (ruling 5 not implemented). The release gate doesn't require `compare` | D |
| 27 | P2 | A22, B11, A23, A46 | Timing and shards: `check (timing)` can still skip; the shard guard reads 60% while shard 1 runs at 83–95%; nothing ties shard counts to the matrices | D |
| 28 | P2 | A24, A25, A26, A27, A18, A43, A47, A48, A33, A35, B13 | Guards that can't fail or miss things. List-form `pytestmark`. M68's T5 with no talks. The owner check accepting merged milestones. The redirect test. The no-platform-maths guard. The money guard's reach. The budget-lock regex. Five target tools exiting 0. Reorder tests covering 10 of 17 kinds. The turn guard's reach. The draw guard's reach | D |
| 29 | P3 | A51, A52, A53, A55, A56, B15, P26, P27 | Raw keys and labels on screen. Front-end arithmetic. Local formatters. Coverage shows 2 MHz of 60 held. Text faults | A |
| 30 | P3 | A54 | Palette recents keyed by save name and never cleared | A |
| 31 | P3 | A34, A36, A58, B12 | Docs drift: stale key comments, CLI help without 1995, comments against code, CLAUDE.md's shard counts | D |
| 32 | P3 | A45 | Known-miss bounds wider than their readings | C |

## Product manager rulings (2026-12-19)

1. **The nightly is green, or every red row has a bound.** "Red by decision" ends. Each of M10 T2, M13b.T5 and M27 40.10 T1 is either met by game tuning or recorded in `known_misses.py` with a numeric bound and an owner that is an unmerged milestone (M71r-A while it runs, then M73, v8's balance pass).
2. **The harness must be able to fail.** For every arm:
   - vary the field by large steps (at least ±25%, a sign or ordering flip, and a label boundary);
   - play at least one month after varying;
   - then compare every GET route (failing on any unfilled path parameter, with representative query strings), every action's refusal, every inbox item, every prompt and the CLI's output.

   Every field marked hidden must be planted, and every surface gets its own planted-leak test that must fail. Unmarked hidden fields (B04's list and A05's) are marked.
3. **One valuation path for every acquisition:** the player's bids, rivals' bids, rival startup purchases, world group purchases and the player's own exit all go through one function with the net-cash floor. Net cash includes a bank's reserves, securities and investments.
4. **Shown numbers use only what is shown.** A contract talk's opening, ranges and Skip come from revealed ranges' centres (formulas §4), not true current ability.
5. **A bargain gain is non-operating** (`NON_OPERATING`), so it never reaches operating history or valuations.
6. **Sensible-player changes need a reason a real player would give.** Each change A28, A30 and A31 names is either justified as play in "Decisions made", or reverted and the game tuned instead.
7. **Start years are history.** An incumbent exists only from its founding date (or the start, if founded earlier), at its size for the start year. Entrants arrive at their founding dates. Investors exist from their founding dates.
8. **Every playtest bug gets a test that reproduces it** (unit, API or Playwright) before it is fixed.
9. **Releases** require a first-attempt green `check`, `e2e` and `compare` on the exact commit (ruling 5, now enforced).

## Resolution: lane C (M71r-A)

Lane C's items, as built on branch `m71r-a` (`docs/tasks/M71r-A-review-12-engine-and-people.md` has the decisions and the readings). Playtest 7's cards 4, 5 and 11 were re-played through the interface (Playwright, template mode) on the branch; what each now shows is in the rows below.

| # | Resolution |
| --- | --- |
| 1 | Fixed. A contract talk's opening, ranges, Skip and market value come from the revealed ranges' centres (`contracts.shown_skills`, `shown_ability`, `reservation_of`); a founder's skills are shown exactly. `test_m71r_a_hidden.py` (R12-01's own pair: every skill moved, every shown range held) and the harness's `Person.skills` arm |
| 2 | Fixed. Every acquisition and exit is priced by `valuation.price_cents`, floored at net cash; net cash counts cash, a bank's reserves and securities and an insurer's investments (`NET_CASH_ASSETS`). Rival startup purchases, world purchases and the player's own sale use it; a stale counter resets when the price moves; a rival raises no round while a deal for it is open. A02's three reproductions and the property test `test_no_acquisition_creates_cash` (`test_m71r_a_acquisitions.py`) |
| 4 | Fixed. The harness (`tests/hidden/`) varies each field by a large step (reflected across its scale, another choice, or across a word band's edge), plays a month from both copies and compares every GET route (179, path parameters filled, query strings; fails on one it can't fill), action refusals, inbox, prompts, conversations and the CLI; every marked field is planted (`carriers.py`), and each surface has a planted-leak test. 105 tests green (13.8 min locally). Leaks it found and fixed: contract talks (item 1), morale reasons from true terms, an acquisition talk opening from the hidden board bar or exact counter, the product page's output, pace and churn from true skills, tags and chemistry. `test_m71r_a_estimates.py` reproduces the last three |
| 5 | Fixed. "Red by decision" ends: M10 T2 is met (+5.8 founder points; main 4.92) and read as a row, so a miss fails. M27 40.10 T1 reads 1.228x (main 1.356) and is bounded at that reading, owner v8. M13b.T5 is bounded at 6 of 10 (red on main since M68; owner v8, the balance pass ruling 1 calls M73), and so is E2's event morale at 4.05 points (seed variance: 1 of 30 seeds out on main and on the branch). Sensible-player changes: counters for seniors and above (executives included) kept as play, since a rival now offers above current pay (countering everyone was re-tested: M46's lift 0.7% and 68.9 T5 0.156, against 5.4% and 0.082 seniors-only); the contract spread 0.06 kept as a deliberate narrowing (formulas.md); M27's automated arms renew only. `test_m71r_a_balance.py`, `test_m71r_a_rows` (the brief's decisions have the readings) |
| 6 | Fixed. An agreed offtake pays the agreed price (`price_bp` on the quote and the deal); an allied acquisition agreed in talks opens its deal, and an agreed bid the target refuses is an error, never a silent "agreed". Card 11 re-played: agreed at 12,954 $/t (102% of the quote), and the offtake row reads "pays 12,954" (was the quote, 12,700). `test_an_agreed_offtake_pays_the_agreed_price`, `test_an_allied_acquisition_agreed_in_talks_opens_its_deal`, `test_an_agreed_bid_the_target_refuses_is_an_error` |
| 7 | Fixed. A rival's offer is max(market × offer_mult, salary × (1 + `rivals.poach.pay_premium` 0.03 × appetite)), so it never sits below current pay; `rivals.poach.leave_penalty` −0.3 → −0.5 (M5's value) keeps M10d's staff lost to rivals at 0.57 a year (main 0.53; 1.85 at −0.3) with 29% of answered approaches accepted (main 15%, band 10–40%); "Poach from" matches role and function and never offers a CEO or executive; the counter talk states the rival's offer in the person's own voice. Card 5 re-played: "Salesforce offered Eric Brown $200,000.00 to $220,000.00 a year … My position is $214,000.00"; Poach from Salesforce brought a senior, not its CEO. `test_a_rivals_poach_offer_sits_above_the_targets_pay`, `test_poach_from_a_rival_never_brings_its_ceo_into_an_engineer_seat`, `test_the_counter_talk_shows_the_rivals_offer_in_the_persons_own_voice` |
| 8 | Fixed. One-to-ones are in the person's voice (shown morale, stated wishes) and their reactions vary by person and answer; a broken promise is the one the talk made (its baseline is the pay before the talk's raise); Promote proposes a raise (`org.promote_raise` 0.10). Card 4 re-played: "Grace Nguyen: Thanks, that means a lot. I'm still working out where I want to go here."; the promise made and the one judged broken both read "$132,000.00 a year by Jul 2010"; Promote and raise pre-fills $132,000, "Up 10.00% from $120,000". `test_a_one_to_one_is_in_the_persons_voice_and_varies_by_person`, `test_a_broken_raise_promise_is_the_one_the_talk_made`, `test_promote_and_raise_proposes_a_raise_not_a_cut` |
| 9 | Fixed. An overdue contract multiplies the player's people's leaving chance by 1 + `overdue_leave` × months overdue (`overdue_leave_factor` now has its caller in the hiring phase). `test_an_overdue_contract_raises_the_leaving_chance` |
| 10 | Fixed. The emergency recruiter's base is `hiring.emergency_base_salaries` (7.5) × the leaver's salary, not the company's cash. `test_the_emergency_recruiter_costs_a_share_of_the_leavers_pay_not_of_cash` |
| 11 | Fixed. The tutorial's acquisition script decides on the talk's opening, never `skip_terms`; mentoring `q_mid` 1 and `q_span` 9 sit on the attribute scale (gain 1.2: the same gain per point of gap), validated at load. `test_m71r_a_balance.py` |
| 12 | Fixed. A bargain gain posts to DISPOSAL 4930 (non-operating); an upgraded save pays for stakes bought before; world purchases and buy-outs settle stakes and founder holdings, payouts capped at the price; integration re-parents brands and stakes; an associate's losses stop at 0. `test_m71r_a_holdings.py` (10 tests) |
| 32 | Fixed. Known-miss bounds no wider than their readings: V4.T2 worse_than 6.0 → 5.0; V5.T1.ev_integrator 0.446 → 0.355 with the score signed (a reading on the wrong side is a miss); M51.T2.no_acquisitions 0.13 → 0.10. `test_known_misses.py`, `test_v5_t1_known_misses_cover_only_the_side_they_were_read_on` |
