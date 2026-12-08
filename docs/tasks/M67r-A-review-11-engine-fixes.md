# M67r-A: Review 11's engine fixes (lane A)

**Goal:** close review 11's engine items: acquisitions priced at least at net cash, stakes paid when a company is bought, exact payroll and repricing, stable keys for every old stream, and guards that regained their reach after M56. **No new features.**

**Findings:** `docs/reviews/review-11-consolidated.md` items **8 (payroll and repricing only), 10, 11, 12, 24–26, 28, 29, 35, 37 (ADRs) and 39 (price-war threshold)**; the reviewers' files for detail · **Rulings:** 4 · **Depends on:** `m62-done`, `m63-done`, `m65-done` · **Lane:** A, alongside M67r-B, M66 and M59b

## Authority

The P1s here (8 and 10) are reported and ruled: **fix them; don't stop for them.** Stop only for a new P1 the reviews didn't name.

## Lane

- Its own session, in its **own clone or worktree**, on branch `m67r-a` from `main`.
- **Owns:**
  - `tst/sim/mna/`, `tst/sim/group/stakes.py`, `tst/sim/hiring/`;
  - `tst/sim/rivals/strategy/` (repricing, reactions, buy-a-threat);
  - `tst/sim/` stream call sites for item 35, `tst/db/history.py`, `tst/balance/m30.py`;
  - `tests/money_guard.py`, `tests/unit/test_sim_purity.py`, `tests/unit/test_m30_memo.py`;
  - the API views in item 29, `docs/adr/` (a new ADR for the sim-core dependency, ADR-0013's rows);
  - `balance.yaml` keys these fixes need.
- **Must not edit** M67r-B's files: `tst/sim/people/`, `tst/sim/negotiation/`, `tst/sim/talks/`, `tst/sim/media/actions.py`, `tst/conversations/`, `tst/api/` (except item 29's views), `tst/sim/modes/tutorial.py`, `known_misses.py`, the balance tests. Nor M66's front end, or M59b's workflows.
- **No fixed merge order:** the first ready merges first; the other merges `main` and re-records what it must.
- CLAUDE.md §9's decision rules apply.

## Sub-tasks (commit after each, each with the test the finding names)

1. **Acquisitions at net cash** (item 10, ruling 4):
   - a target's value and reservation are floored at net cash, for the player's bids and rivals' alike;
   - a bargain purchase books a gain;
   - goodwill is never negative (property test);
   - **tests:** the three reproductions (Bank of America–SVB, Adyen–American Express, the player's Adyen bid) give no net cash gain at purchase.
2. **Stakes at closing and failure** (item 11): at closing, every `Stake`, `PublicHolding` and `PersonalStake` in the target is paid at the deal price, against 1820/1830 with the gain or loss, as angel stakes are; on failure, it is written off. **Tests:** the Dexcom reproduction, the founder's shares, and a listed rival's bankruptcy.
3. **Buy-a-threat under ADR-0010** (item 12): the listed bar and tender, no subsidiary buyers, and the target's rows cleared.
4. **Exact money** (item 8's engine part, item 39):
   - payroll by cumulative entitlement, reset on a salary change (a 10,000,001¢ salary books 10,000,001¢ over a year);
   - repricing with integer arithmetic and an explicit tie rule (the 4.5¢ case);
   - the price-war threshold compared in integers.
5. **Guards' reach** (items 24–26):
   - `m30.py` rejects a `CoreState.meta` that disagrees with `save_meta`, and uses `isinstance`;
   - TST's ledger rejects non-USD lines and unknown dimensions at entry;
   - the money guard treats `dmath.*` (any float-returning sim-core function) as float;
   - the purity scanner bans `simcore_*` side packages, `sqlite3`, `uuid` and `secrets`;
   - `MEMO_CHECK` runs with `strategy.from_turn` lowered and on a late save with a CEO;
   - M62's `_revenue` memo is fixed, and memo keys include the balance and data they read.
6. **Stable keys for the old streams** (item 35): every stream F42 lists moves to `text_key` or stable ids, robotaxi's `city_index` included. Outcomes change: re-record every fixture once, with the reason, and show the first commit where each fixture fails (ruling on re-records).
7. **Small items:**
   - June's prune works before 2010 and uses an index whose query plan has no scan (item 28);
   - `is None` at item 29's sites, with the turn guard widened to all of `tst/`;
   - an ADR for the sim-core dependency;
   - ADR-0013's `negotiation` row;
   - the ADR index row for 0021.
8. **Close-out:**
   - re-run every earlier guard and the nightly on the branch (rule 7). M67 retunes what moves; record each reading;
   - fill in the consolidated file's Resolution column for lane A's items;
   - CHANGELOG;
   - merge with `Milestone-Tag: m67r-a-done` and confirm the tag.

## Acceptance criteria

- [ ] No acquisition creates cash or negative goodwill; every stake is settled when its company goes.
- [ ] Payroll and repricing exact; the money guard flags a planted `cents * dmath.exp(...)`.
- [ ] Every stream keyed by stable identities (insertion and reorder tests).
- [ ] `make check`, `make check-timing`, `determinism` and CI `e2e` green on the first attempt (ruling 5); merged with `Milestone-Tag: m67r-a-done`.

## Decisions made

1. **The docs branch (rule 9).** PR #133 (`docs-review-11`) could not merge: its `e2e (shard 1/4)` failed in `e2e/m65.spec.ts:76` (a Mantine modal's overlay intercepted the click on `launch`). The PR changes only docs, and `main`'s e2e is green on the same code. Ruling 5 forbids re-running it, so `docs-review-11` was merged into `m67r-a` instead; its commits reach `main` with this milestone's merge.
2. **Net cash** (sub-task 1) is cash plus the (credit) balances of debt, deposits (2310) and claims reserves (2320), never below 0. It floors the fundamental value, the reservation and a listed rival's market cap. A price below book equity credits the difference to 4900 (other income) on the acquirer's closing entry; goodwill is `max(0, price - equity)`. No new balance keys.
3. **Stakes** (sub-task 2) settle in phase 7 (`p7_stakes`), after `p7_mna`'s closings and before `p7_insolvency`; a company is "bought" when a deal on it closed this turn and "gone" when it is not alive. A group stake's proceeds are its basis points of the price; the founder's listed shares are paid at shares/shares outstanding of the price, against their book cost on the personal book; the founder's own company is skipped. Inbox lines go only to the player's group.
4. **Buy-a-threat** (sub-task 3) reuses `mna.board` and `mna.tender`: the price is the reservation, or for a listed target at least `ceil(cap x (1 + bar))`; the board accepts at a premium of at least `board_bar(z)`; otherwise the tender succeeds at `tender_chance`, and a failed one costs `tender_fee` (Dr 6900, Cr cash) and is recorded as the move `buy_threat_tender_failed`, which counts for the cooldown and reads as "acquisition" in intelligence. The buy-a-threat generator's first uniform is unchanged; the bar and tender draw after it on the same stream.
5. **Payroll** (sub-task 4) is anchored to the calendar, not a stored start: month k of the year (k = turn mod 12) pays `annual x (k+1) // 12 - annual x k // 12`, so any twelve consecutive months starting in January sum to the salary exactly, with no schema change. A salary change takes effect at the next month's slice (at most one cent off a day-count pro rata). The founder's salary and FX translation use the same function.
6. **Repricing ties** (sub-task 4) go to the even cent (27¢ halfway toward 0.75 is 4.5¢: 4¢). The price is found by integer bisection on exact fractions; powers are repeated multiplication (`_int_power`), because M35a's guard reads every `**` in the sim as a float power.
7. **`derived_from`** (sub-task 5, `tst/sim/state.py`): a per-state memo keyed by its inputs' identities that holds the inputs (so an id is never reused while kept) and recomputes when they differ. Used for M62's revenue memo, FX booked prices, antitrust markets and pitch fit.
8. **`PersonalEntry` is not checked at entry** (sub-task 5): a balance test (lane B's file) builds one with a deliberately bad line. Only `LedgerEntry` refuses non-USD lines and dimensions other than one int `division_id`.
9. **The late-save `MEMO_CHECK`** (a 2030 dynasty save with an appointed CEO, three months) takes about six minutes, so it is marked `nightly`; M62's strategies from turn 3 (15 months) run in `check`.
10. **The turn guard** (sub-task 7) exempts `x_turn or 0` (a default, not a truth test) and flags every other truth test of a turn name in `tst/`.
11. **The prune index** (sub-task 7) is partial: `ix_candidate_closed` on `(COALESCE(resolved_turn, expires_turn), person_id) WHERE status != 'open'`, which the chunk query's plan uses with no scan and no temporary B-tree (`0074_m67ra`, schema 74).
12. **What stays positional** (sub-task 6, ADR-0013's amendment): turns, years, attempts, stored record ids, stage indexes within a fixed sequence, a block's number in its region, and pharma's k-th licensed asset of a year (a counter, not a list position). Stored `rival_key`s that encode positions are save data and stay (follow-up 2).
13. **Tests that relied on seed luck** (sub-task 6), changed without weakening any assertion: `test_turn`'s balance founds no startups (it reads only the companies it builds); `test_incumbents_keep_books` counts every company in business after the month; the M12r premium test compares each month's exact pay; the inbox round with no investor uses seed 3 (seed 2 now draws a term sheet); product replay finds its product by name; `test_persistence` expects schema 74.
14. **E2e save tools** (sub-task 6): `tools/e2e_m16_save.py` plays whole quarters (at most four) until two rival startups can be kept as brands (one by July 2010 on its seed now, two by October), and `answer_open` answers a critical decision first (the save is read only until it is).
15. **The guidance persistence fix** (found by 14): forming a holding company moved the listing's guidance in the state but left the operating company's rows in the save; rows whose key has gone are now deleted (`tst/db/state_io.py`). Not a finding of review 11; fixed because it broke the M16 tests' state-cache check.
16. **Two fixes to sub-task 4 landed in sub-task 6's commit:** `_int_power` (decision 6) and the premium test (decision 13), both found by the full run after it.
17. **Re-records** (ruling on re-records): every fixture once, on the final engine, with the first failing commit of each in `CHANGELOG.md` (5e398751 for M30, M45 and M50b's short checks; 01a30317 for the golden snapshots and M28; 16ce5a8 for M55).
18. **M30's `research_heavy` seed 2** goes bankrupt in month 21 under the new stream keys. On `main` and on eaa78f9 (before sub-task 6) the same game has $43k in month 21 and is below zero by month 29, recovering later. It is seed luck on a marginal game; the nightly's guards are the measure (reading below).
19. **Stopped before merging: a cross-platform defect (Reece, 2026-12-08).** On 2b8c0609 the `determinism` workflow's `compare` fails: `full_integrator` seed 2 first differs after turn 97, in one leaf of 808,556 (`state.subs['people'].people[1919].skills.items[4]`, person 1920's `hardware_design`: Linux 12.828603174169382, `0x1.9a83eacdcd6adp+3`; Windows 12.82860317416938, `...6acp+3`; dump run 48008594670). The person is generated in that month, and the generator's sixth standard normal is 3.7668, in numpy's ziggurat tail (|z| > 3.6542). numpy computes a tail draw with the C library's `log1p`, which MSVC and glibc round differently on some inputs, so `Generator.normal` is not platform-exact in its tail. The defect is on `main` too; `main`'s ten determinism runs pass only because none of their tail draws hits a disagreeing input. The new stream keys (16ce5a8) reseed the runs, and one now does. Reece's ruling: fix it in sim-core (a platform-exact normal) rather than in TST; M67r-A stays unmerged until TST adopts that release, then re-records once more and merges.
20. **Nightly readings on the branch** (run 48003290519 on de8cc70d; `main`'s last nightly, 47834439577 on 35e435c, passed every guard). Ten guards miss on the branch: M8 support 1.0800 (>= 1.08); M13b 27.5 (6 >= 7); M17 33.6; M19 35.6 (0.0976, band >= 0.1); M21 38.5; M27 40.10 (1.516 <= 1.2); M37 target 1's same-code differential, standard and dynasty; M50 60.3 targets 2 and 3; M54 T5 (12.8%). The brief has M67 retune what moves. Under CLAUDE §9 rules 2 and 4 each still needs the 30-seed comparison against `main` before merging; that waits for the sim-core fix (decision 19), because adopting it changes the runs again. The nightly's `durations (e2e 2/4)` failure was M18's sale spec, fixed in 2b8c0609 (decision 14's tool, M18's permitted save).

## Follow-ups

1. **Lane B / M67:** `PersonalEntry` could refuse bad lines at entry like `LedgerEntry` once the balance test that builds a bad one is changed (decision 8).
2. **Stored positional `rival_key`s:** chain companies `(7, index)`, incumbents `(0, i)` and entrants `(1, i)` encode list positions in save data; moving them to stable keys needs a migration.
3. **Streams outside F42's list still keyed by position:** `era_window` (fab's future node windows `1000 + j`), `dynasty`'s successor nodes `(0, 0, j)` and entrants `(3, category index, year)`, `market`, `scenario`, telecom's `(0, 3, area index)`, platforms' platform id and OEM key, and `lead_reveal`'s observer and company database ids.
4. **The m65 e2e flake** (decision 1): a modal overlay intercepted `launch` on a docs-only PR; M66 or M59b could make the spec wait on the modal's close.
5. **`research_heavy`** is marginal on several seeds (decision 18); M67's balance pass may want to look at the script's early burn.
6. **sim-core: a platform-exact normal (blocks this merge; brief: Reece77/Sim-core `docs/tasks/sim-core-0.6-platform-exact-draws.md`, branch `claude/m67r-a-engine-fixes-l7a2lt`).** A generator's `normal`/`standard_normal` that agrees on every platform, for example numpy's ziggurat with its tail (and its wedge test) recomputed with `dmath`, or an inverse-CDF draw, released as a sim-core minor version (outcomes change); then TST adopts it, re-records its fixtures and M67r-A merges. Large-mean `poisson` and any other libm-backed distribution want the same audit (M57r-A's `poisson/42` probe covers one).
