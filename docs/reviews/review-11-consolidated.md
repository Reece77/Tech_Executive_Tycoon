# Review 11, consolidated (product manager, 2026-12-07)

Two independent read-only reviews of `main` at `2ddd9935` (`m59-done..main`: M57r-A/B, M60, M50b, M57, M56, M61–M65, PR #131):

- **Codex** (`codex-review-11.md`): 16 findings, ids `C01`–`C16`.
- **Fable** (`review-11.md`): 44 findings, ids `F01`–`F44`.

Merged into **40 items**: 12 found by both reviewers, 28 by one. The severity is the product manager's, as review 10 defined it. Both reviews agree on what is sound: **M56's move onto sim-core changed no result**; money posts exact and balanced (22,801 entries; a 324-turn game); review 10's engine fixes hold; the five tutorial chapters complete.

**The pattern.** This is the third review in a row to find hidden values leaking through paths a feature's own tests never looked at: intelligence, headlines, morale breakdowns, inbox lines, Skip prices, negotiation openings, and refusal messages. Per-feature paired tests keep missing routes, and several can't fail on the field they name (F12). Ruling 1 replaces them with **one generic harness**.

Owners:

- **M67r-A**: engine, economy, money and determinism.
- **M67r-B**: hidden values, conversations, tutorial content and balance guards.
- **M66**: front end, already running.
- **M59b**: CI and timing, to be restarted.

## Findings

| # | Sev | Found by | Finding | Owner |
| --- | --- | --- | --- | --- |
| 1 | P1 | C01, F03 | Untold poaching approaches leak: Rival Intelligence's moves and guess, a "poaching" stance event recorded before disclosure, the headlines' facts and prompt (with the employee's name), and probably the CLI | B |
| 2 | P1 | C02 | The rival's exact poaching offer: retention shows a band, but Skip returns the true offer, and the counter preview's risk band is computed from it | B |
| 3 | P1 | C03, F25 | A contract's opening ask, ranges and prompt move with hidden ambition and loyalty; Skip's unrounded midpoint recovers the reservation to about 0.8% | B |
| 4 | P1 | C04, F06 | The hidden relation score shifts every company deal's opening, zone and Skip price; a licence-out's Skip inverts it exactly | B |
| 5 | P1 | F01, F02, F05 | The morale page leaks M63's hidden values. Its target and "Other" carry the ambition term unrounded (ambitions recoverable without a one-to-one). Stored reasons read `ambition:<kind>` with the true kind. The relationships term is the unrounded mean of true relationship values (chemistry) | B |
| 6 | P1 | F04 | Review 10 #4 unfinished: signing a creative lead checks cash against the true fee and prints it in the refusal and the inbox | B |
| 7 | P2 | F07 | Review 10 #4 unfinished: a one-to-one's exact morale change, scaled by hidden loyalty, in the inbox line and the career page's reason points | B |
| 8 | P1 | C05, F30 | Money: float `math.ceil` on the contract reservation and counter floor (one cent decides acceptance); payroll rounds a yearly salary 12 times (a 10,000,001¢ salary books 9,999,996¢); January repricing and the poaching offer band multiply cents by floats | A (payroll, repricing); B (`contracts.py`, `deals.py`) |
| 9 | P1 | C06, F24 | The told-or-not draw for a poaching approach is keyed by the rival's storage id, not `rival_key` (review 10 ruling 3) | B (`approaches.py`) |
| 10 | P1 | F08 | Acquisitions are priced without the target's cash, and integration hands its cash to the buyer. M62's rivals buy cash-rich banks for a fraction of their cash (Bank of America paid $5.61B and received $21.68B), and the player can too (a bid of $4.37B nets +$15.7B). Goodwill goes negative. Every entry balances, so no guard sees it | A |
| 11 | P2 | F09 | When a rival buys a company the player holds a stake in, the stake is never paid; it stays open at cost for ever. The same happens to the founder's shares and to a listed rival's failure | A |
| 12 | P2 | F28 | M62's buy-a-threat skips ADR-0010's rules (listed bar, tender, subsidiary buyers) and leaves the dead target's rows | A |
| 13 | P2 | C10, F23 | Search links subsidiary and retired products to a screen that refuses them; every facility that isn't a fab, refinery or assembly links to Cloud; the palette treats pending unlocks as open | M66 |
| 14 | P2 | C12, F38 | The navigation's redirects are data only: the new paths show "does not exist" or throw the player to the menu; `competitors/<non-numeric>` spins; the docs say otherwise | M66 |
| 15 | P2 | C09 | Recruitment's Negotiate opens the old `hire` kind, not M63's contract talk (hire and poach occasions) | B (API, engine); M66 (button) |
| 16 | P2 | C08, F41 | The budget can lose a charge if the process exits between release and record, and bills a call started in November to December. Events' `add_spend` uses a thread lock only. `MAX_OUTPUT_TOKENS` isn't tied to sim-core's | B |
| 17 | P2 | F19 | Skip on a contract talk can fail on founder energy and then locks the person out for six months (ADR-0023 point 5: Skip is always available) | B |
| 18 | P2 | F20 | Raise requests: a walked renewal's cooldown blocks the raise talk; answering with an ordinary raise doesn't clear the request | B |
| 19 | P2 | F21, F22, C11 | Tutorial chapter 3's coach names the wrong rival, and its hint offers an answer (a price cut alone) that fails the chapter. Chapter 5 passes without the negotiation it teaches | B |
| 20 | P2 | C14, F10 | Turn-time guards sit on their line and went green by re-runs (`m63-done` was tagged off attempt 2 of 4). Green runs restored saves from before M62, a missing save skips instead of failing, and January is never timed | M59b |
| 21 | P2 | F11 | The scheduled nightly skips on a 25-hour window and a skipped run reads success: M63's merge never got a scheduled nightly | M59b |
| 22 | P2 | F12, F36 | Paired-state tests that can't fail on the field they name (ambitions chosen to cancel, loyalty compared where it never reaches, chemistry without the morale page); no hidden field marked with `hidden_field()` | B (ruling 1) |
| 23 | P2 | C13, F13, F14, F15 | Guards. M50's test drops unmeasurable rows. `M51.T2.hard_rivals` is still owned by merged M62 (now passing). The owner check allows merged milestones. Three rows carry no number. M46's listed capital and M31 T3 are red with no row. M62's targets have no test | B |
| 24 | P2 | C07 | The state-cache mapping silently ignores `CoreState.meta` when it disagrees with `save_meta` (two different states, one digest) | A |
| 25 | P2 | F16, F31 | Guards lost reach in M56: the money guard no longer treats `dmath.*` results as floats; the purity scanner misses `simcore_*` side packages, `sqlite3`, `uuid` and `secrets`; a non-USD ledger line would save as bare cents | A |
| 26 | P2 | F17, C15, F32 | `MEMO_CHECK` never reaches M62's or PR #131's caches (it plays only 30 months from 2010); one M62 memo breaks it; some memo keys omit balance and data | A |
| 27 | P2 | F18 | M61 re-recorded M37's and M32's fixtures blaming M56; the cause was M57's MTN incumbent. The CHANGELOG and M61's decision 6 are wrong | B (docs) |
| 28 | P3 | F26, C16 | June's candidate prune does nothing before 2010 in a 2000 or 2008 game, and its chunk query still scans | A |
| 29 | P3 | F27 | `x or turn` falsy-zero turns outside `tst/sim` (family, equipment, rival views, meetings) | A |
| 30 | P3 | F33 | Tutorial chapters 4 and 5 start with a funding history that contradicts the ledger; ARR reads 0 until the first month | B |
| 31 | P3 | F34, F35 | No crash or race test covers `contract`; the reply validator accepts "Done deal.", "I quit." and currency in words | B |
| 32 | P3 | F37 | Help level and seen cards keyed by save id, never cleaned or copied | M66 |
| 33 | P3 | F39 | CareerPanel hard-codes equity steps and contract terms that live in `balance.yaml` | M66 (with the API values) |
| 34 | P3 | F40 | Tutorial chapters 2–5 are tested only by the engine script; nothing asserts five chapters | B |
| 35 | P3 | F42 | Older streams are still keyed by file or list position (about 20 streams, including robotaxi's `city_index`, which review 10 named) | A |
| 36 | P3 | F43 | Weekly-file detection misses list-form `pytestmark`; nothing ties the Makefile's shard count to `check.yml`; `tag-milestone` should require a push to this repository | M59b |
| 37 | P3 | F44 | Docs drift: no ADR records the sim-core dependency; ADR index row 0021; ADR-0013's `negotiation` key; CLAUDE.md's shard counts; two negotiation tunables in code | A (ADR, ADR-0013); M59b (CLAUDE.md counts) |
| 38 | P3 | F29 | Design gap: a due renewal has no consequence, and Skip can cut pay sharply | Reece (ruling 6), then B |
| 39 | — | C, F | Price-war eligibility multiplies cents by a fraction (C, sound otherwise); CLI path of #1 (F, plausible) | A; B |
| 40 | — | both | Found sound: M56 identical; money exact; review 10's lane A fixes; Host and Origin on all 457 routes; contract crash and race safety; template mode | — |

## Product manager rulings (2026-12-07)

1. **One generic hidden-value harness.** Mark every hidden field with sim-core's `hidden_field()`. The harness is a test that, for each hidden field in turn, takes a played save (at least one month after the change), varies that field, then serializes every API route (GET and every action's refusal message), every inbox item and every LLM prompt, and asserts they are byte-identical. Its arms come from `hidden_names()`, so a new field is covered automatically. Per-feature tests stay as extra coverage. M67r-B builds it first and fixes what it finds; a later milestone can't merge with a red harness.
2. **Public projections, not true values, for every shown number:**
   - an opening, a range, a Skip price, a preview or a risk band is computed from what the player can see, with seeded public noise;
   - the true value stays in the engine's acceptance check only;
   - Skip prices round to the shown step in the counterpart's favour (#3), for every zone kind, acquisitions included.
3. **#5: close, don't document.** A morale reason whose cause is an ambition is stored under a neutral key ("wishes") unless the kind is among the person's stated wishes. Formulas §68.8 is corrected to match §68.10. The morale page shows terms from label points and rounds what it shows.
4. **#10: a target is worth at least its net cash.** A target's value and reservation are floored at net cash. A price below the target's fair value books a bargain-purchase gain, never negative goodwill. Until that lands, sector-capital companies stay out of `threat()`.
5. **Re-runs:** a failed required check is never re-run to get green, except for an infrastructure failure shown by its log (runner lost, network). `tag-milestone` tags only off the first attempt's success. M59b writes this into CLAUDE.md §9 rule 5.
6. **#38 for Reece** (default, pending his answer): an expired contract rolls on month by month at current pay. Each overdue month costs −1 morale (to −6) and raises the leaving chance. A renewal can't cut pay below current unless the person agrees in the talk, so Skip never cuts pay.
7. **M50's failures clause (#23):** an unmeasurable row fails. M67 re-measures it on seeds 1–30; if it is still unmeasurable, it stops and asks for a re-band.
8. **Known misses:** only unmerged milestones can own a row (the owner check reads the roadmap). Every row carries a number. `M51.T2.hard_rivals` is removed if it passes on M67r-B's nightly.

## Resolution: lane A (M67r-A)

Lane A's items, as built on branch `m67r-a` (`docs/tasks/M67r-A-review-11-engine-fixes.md` has the decisions and the readings):

| # | Resolution |
| --- | --- |
| 8 | Lane A's part fixed. Payroll pays each month's cumulative entitlement (`month_pay_cents`), so a 10,000,001¢ salary books 10,000,001¢ over a calendar year. January repricing is exact (`stepped_price_cents`: integer bisection, nearest cent, ties to the even cent; 27¢ toward 0.75 is 4¢). Lane B owns `contracts.py` and `deals.py`. |
| 10 | Fixed. A target's value, reservation and listed market cap are floored at net cash (cash less debt, deposits and claims reserves). A price below book equity books a bargain gain to 4900; goodwill is `max(0, price - equity)` (property test). The three reproductions are tests. |
| 11 | Fixed. In phase 7, after closings, every `Stake`, `PublicHolding` and `PersonalStake` in a company bought this month is paid at the deal price against its carrying amount, with the gain or loss. A failed company's holdings are written off. Tests cover Dexcom, the founder's shares and a bankruptcy. |
| 12 | Fixed. A subsidiary never buys. A listed threat's board takes a premium at or above its bar; otherwise a tender at 28.3's chance, and a failed tender pays fees and counts as the buyer's bid. Integration clears the target's listing, research, strategies, wars and copies. |
| 24 | Fixed. M30's digest refuses a `CoreState.meta` that disagrees with `save_meta`, and uses `isinstance`. |
| 25 | Fixed. The money guard reads sim-core's float-returning functions (a planted `cents * dmath.exp(...)` is flagged). The purity guard bans `simcore_db`, `simcore_llm`, `simcore_testing`, `sqlite3`, `uuid`, `secrets` and `tempfile`. A ledger entry refuses non-USD lines and unknown dimensions. |
| 26 | Fixed. `MEMO_CHECK` plays M62's strategies from turn 3 (in `check`) and a 2030 dynasty save with a CEO (nightly). `_revenue` and the other balance- and data-reading memos key on their inputs (`derived_from`). |
| 28 | Fixed. The prune runs before 2010 and uses the partial index `ix_candidate_closed` (migration 0074); the test reads the query plan. |
| 29 | Fixed. `is not None` at every site; the turn guard covers all of `tst/` and catches every truth test of a turn. |
| 35 | Fixed. 25 streams key data entities by `text_key` or a stable id; insertion and reorder tests cover them. ADR-0013's rows and amendment say what is still positional, and why. Fixtures re-recorded once. |
| 37 | Fixed. ADR-0027 records the sim-core dependency; the index rows for 0021 and 0027 are added; ADR-0013's `negotiation` row matches the code. M59b owns CLAUDE.md's counts. |
| 39 | Lane A's part fixed. The price-war threshold is compared in exact fractions. |
