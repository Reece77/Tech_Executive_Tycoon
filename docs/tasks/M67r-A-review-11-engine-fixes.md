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

(filled in by the session)

## Follow-ups

(filled in by the session)
