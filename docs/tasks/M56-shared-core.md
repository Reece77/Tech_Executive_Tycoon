# M56: the shared core (engineering, single lane; SC-3)

**Goal:** Tech Startup Tycoon runs on sim-core's kernel and registries (`Reece77/Sim-core`, tag `v0.3.0`) with **no change to any result**: every draw, every ledger entry, every golden snapshot and every state-cache digest is what it is on `main` today.

**Plan:** step 5 (SC-3) of `docs/sim-core-plan.md` in `Reece77/LawGame` (read-only), plan decisions 6 and 8 · **Adoption notes:** sim-core `docs/adoption.md`, "Both games" and "Tech Startup Tycoon (SC-3)", and its 0.2 and 0.3 sections · **ADRs:** sim-core SC-0001 to SC-0013; TST ADR-0002, 0003, 0006, 0012, 0013, 0024, 0025 · **Depends on:** `m57-done` and v6.1.0 (`main` at `14d9565`) for sub-tasks 0–1; started at once from `main` `14d9565` (decision 6) · **Lane:** single engineering lane beside M61 (balance) and M64 (front end); it never edits `frontend/`, nor M61's tunable files and fixtures · **Merges with:** `Milestone-Tag: m56-done`

## Rules

- **Identical results (the exit test).** Golden snapshots (`tests/golden/snapshots/`), M30's state cache (`tests/fixtures/m30_state_hashes.json`), the other digest fixtures (`m37_pre_2040_hashes.json`, `m45_dynasty_hashes.json`, `m50b_identity_hashes.json`, the M28, M32 and M50b histories, M55's consumer apps) and the `determinism` workflow's digests stay **byte-identical, never re-recorded**. A move that cannot pass is cut, and the cut is recorded below with its evidence.
- **Every existing test passes unweakened.** A changed test may only swap an import, a fixture path or a constructor's field name (`company_id` → `entity_id`); anything more is listed under "Tests changed" with the reason, and anything that loosens an assertion is a stop.
- **`make check-timing` within budget** (Reece's rule, M60 decision 6: every month under 1,000 ms runner-adjusted; the early-game budgets at their raw 1.0 s), measured alone, before and after, in a table.
- **sim-core is read-only.** No commit, branch, pull request or workflow there. What TST needs from it goes into "For sim-core 0.4" below, for Reece.
- **Scope is the kernel and registries only** (plan decision 6). TST's people, hiring, org, automation, events, founder and family stay TST's (SC-4, deferred); so do its products, markets, finance and every industry.
- CLAUDE.md §9's decision rules apply.

## Scope

1. **The pin.** `simcore[db,llm] @ git+https://github.com/Reece77/sim-core@v0.3.0` in `backend/pyproject.toml`, locked in `uv.lock`; CI's `uv sync --locked` fetches it (the repository is public: no secret, as PT-M19a found). A test fails on any pin that is not a tag.
2. **Streams.** `tst/sim/rng.py` keeps only TST's own rows and builds `TABLE = StreamTable.build(OWN_ROWS, aliases={"board": "governance"}, legacy_reserved=True)`; every `RngFactory` is sim-core's on that table. Ids 4, 5, 15, 16 and 18 stay TST's through `legacy_reserved`. `text_key` stays TST's (a key helper, not part of the derivation). ADR-0013's table names the core rows as sim-core's.
3. **Money and dmath** from `simcore.kernel.money` and `simcore.kernel.dmath`; TST's copies are deleted and a test fails on a shadow copy (plan guard 15). Errors subclass `simcore.kernel.errors.SimError` (or its generic subclasses) with the same `code` strings, so the API's mapping is unchanged.
4. **The ledger** on `simcore.kernel.ledger`: TST's chart as a `Chart` (the company book `""` and the personal book `9`, owner `person`); `LedgerEntry.company_id` → `entity_id`; `LedgerLine.division_id` → `dims` (`("division_id", n)`); the mappers write the same columns, so the schema and every persisted value are unchanged. Balances keyed by `(entity, account, currency)` only if sub-task 1 shows they leave the state cache unchanged.
5. **State and turn.** `GameState`'s fields registered as sub-states in groups on a `CoreState` (SC-0003); the phase calls inside `turn.py`'s twelve phases registered into sim-core's twelve slots (SC-0005), the frozen order reproducing today's call order exactly; `TurnContext`'s extra fields and `TurnResult`'s extra outputs as `scratch` keys or a TST subclass of the context.
6. **Persistence and LLM.** `simcore_db` (TST's save suffix, sync variable and `backend/migrations` folder) replaces `tst/db/session.py`, `backup.py` and `migrate.py`; `simcore_llm` (TST's story text kinds and the mock's text hooks) replaces `tst/llm/`. TST keeps its tables, mappers, Alembic chain, inbox queries and history pruning.
7. **Guards** from `simcore_testing`: the purity scanner, the stream call-site check, the float-money guard and the golden `--update-golden` plugin, called with TST's roots and banned packages. Every fixture case of today's guard tests is kept.

## Out of scope

TST's people, hiring, org, actions, automation, events, founder and family (SC-4); `KpiProvider` snapshots and `LogItem.entity_id` unless they fall out of sub-task 4 unchanged; hidden-field markers beyond what an adopted type requires; `simcore.kernel.currency` (sub-task 1 decides only whether balances take the currency key); the UI shell (`frontend/src/core/`); any balance, data or design change.

## Sub-tasks (commit after each)

0. **Baseline.** On `main` at `14d9565` (decision 6): the collected test count by marker; `make check-timing` alone (each guard's median and worst month); the stream table's ids and the corpus draws. Record them below.
1. **Spike: currencies.** Show whether M54's currencies map onto sim-core 0.3's currency-keyed balances without changing the state cache. Facts so far: M54 translates and never converts (ADR-0025 point 1), so every TST line is US cents and would carry `"USD"`; but M30's digester hashes `game.balances`, keyed `(company, account)` today, and `PersonalEntry.lines` hold `tst.sim.ledger.LedgerLine` (with `division_id`) inside the state, so a three-part key or sim-core's line class changes the digest unless the digest is read through a recorded form (question 1 below). Deliverable: a throwaway branch run of seeds 1–3 × three strategies for 24 months with each candidate (balances three-keyed in memory; balances two-keyed in memory with `"USD"` added only at sim-core's boundary; sim-core's `LedgerLine` in `PersonalEntry`), and the first differing month of each. If none passes, TST keeps its own currency layer (ADR-0025's indexes, unchanged) and two-keyed balances, and the cut is recorded.
2. **Pin and streams** (scope 1–2). Exit: the corpus draws for TST's rows equal sim-core's `tests/determinism/game_streams.json` (54 rows recorded at `3da2f5b`) plus `media` 76 (M55, since), and the golden tests pass.
3. **Money, dmath, errors** (scope 3). sim-core 0.3's `money` lacks `times_over` and `ceil_div` (M57r-A item 8, added after sim-core's lift): they stay in a TST module that imports everything else from sim-core and redefines nothing sim-core has (the shadow-copy test checks names, not just files), and they go to "For sim-core 0.4".
4. **The ledger** (scope 4), on sub-task 1's result.
5. **State as sub-states** (scope 5, first half). Group GameState's 224 fields (226 with `save_meta` and `turn`, which become `CoreState.meta` and `.turn`) by system, one frozen dataclass per group, registered with `SubStateSpec`. Every read (`state.products`) and every write (`replace(state, ...)`, 622 call sites) keeps working through a TST `GameState` built on `CoreState`; a codemod, not hand edits, rewrites the write sites, and the diff is checked to be only that rewrite. Exit: golden, state cache (question 1) and turn time. If the digest or turn time cannot hold, the move is cut whole (no half-registered state).
6. **Phases into slots** (scope 5, second half). Recount the calls inside the twelve phases (the plan counted 92 at `3da2f5b`); register each as `(slot, name, fn, after=..., before=...)`; a test asserts the frozen order equals today's call order name for name, and `describe()`'s output is committed as a fixture. Exit: golden, state cache, turn time.
7. **simcore_db and simcore_llm** (scope 6). sim-core 0.3's `Migrator` lacks M57r-B's `SaveTooNewError` (review 10 item 34): TST's binding subclasses it to keep the check; listed for 0.4. Exit: integration and e2e tests unchanged.
8. **Guards** (scope 7).
9. **Close-out.** `make check`, `make e2e`, `make check-timing` alone, the `determinism` workflow and the nightly state-cache job dispatched on the branch (`gh workflow run nightly.yml --ref claude/m56-shared-core-y12ahy`, rule 7); the before-and-after tables; CHANGELOG; ADR-0013's table; `docs/data-dictionary.md` only if a column's meaning moved (none should); README index row; "For sim-core 0.4"; merge with `Milestone-Tag: m56-done` and confirm the tag.

## Acceptance criteria

- [ ] TST depends on `simcore[db,llm]` at tag `v0.3.0`, locked; a test fails on a non-tag pin.
- [ ] TST's stream table is built by `StreamTable.build` with alias `board` → `governance` and `legacy_reserved=True`; ids 4, 5, 15, 16, 18 unchanged; every draw identical (corpus).
- [ ] `tst/sim/money.py` and `tst/sim/dmath.py` are gone; a test fails on a shadow copy.
- [ ] The ledger is sim-core's with TST's two-book `Chart` and `division_id` in `dims`, or each part that cannot be is cut and recorded (sub-task 1).
- [ ] GameState's fields are registered sub-states and the phase calls are registered in the twelve slots in today's order, or each is cut and recorded with its evidence.
- [ ] `simcore_db`, `simcore_llm` and `simcore_testing` replace TST's copies and guards.
- [ ] Golden snapshots, every digest fixture and the `determinism` digests byte-identical, never re-recorded.
- [ ] Every existing test passes unweakened; `make check` and `make e2e` pass; `make check-timing` within budget alone (table).
- [ ] "For sim-core 0.4" lists what TST needs; merged through a pull request with `Milestone-Tag: m56-done`; tag confirmed.

## Questions for Reece (before sub-task 1)

1. *(Answered: PM ruling 2026-11-29, approved; decision 3.)* **May the state-cache digester read the new types in their recorded form?** M30's `Digester` labels each dataclass by `module.qualname` and hashes its compared fields in order, and hashes `game.balances` as a map. Registering sub-states replaces the root `tst.sim.state.GameState` by a `CoreState` with a `subs` map; sim-core's `LedgerLine` replaces TST's inside `PersonalEntry`; three-part balance keys replace two-part ones. Each changes every digest although no value moves, which is why PT-M19a cut the same moves (its decision 2). PT-M19b then had your approval (2026-11-28) for a `LIFTED` map: a moved class is digested under its recorded name. **Proposed default:** the same approach in `tst/balance/m30.py`, widened to structure: a `CoreState` digests as the recorded `GameState` (its sub-states' fields' digests in the recorded field order), sim-core's `LedgerLine` as the recorded TST line when its currency is `USD` and its only dimension is `division_id`, and a `(company, account, "USD")` key as `(company, account)`. Any other value (a second currency, another dimension) raises instead of digesting, so no two states can collide; a test proves the mapping sees every field change and that a fresh digest equals the memoised one. The fixture files are untouched. This changes how M30's target is *computed* though not what it measures, so it needs your decision (CLAUDE.md §9). **If no:** scope items 4 (in-memory part) and 5 are cut to SC-4, as in PT; streams, money, dmath, errors, the chart, `simcore_db`, `simcore_llm` and the guards still land.

## Decisions made

1. **Numbers have moved since sim-core recorded TST at `3da2f5b`** (143 commits ago). TST now has **55** own stream rows (sim-core's corpus records 54; M55 added `media` 76, which `StreamTable.build` accepts: outside 1–19, 99 and 200–299); GameState has 226 fields (224 sub-state fields plus `save_meta` and `turn`). The 54 recorded rows draw as recorded; `media` gets a seeded test of its own.
2. **sim-core 0.3 lacks three things TST added after the lift:** `money.times_over` and `money.ceil_div` (M57r-A, exact money), and `SaveTooNewError` in the migrator (M57r-B, item 34). TST keeps them in thin modules beside sim-core's (sub-tasks 3 and 7), not as copies, and reports them for 0.4.
3. **PM ruling, 2026-11-29 (question 1): approved.**
   1. Moved classes are hashed under their old names in `tst/balance/m30.py`, as PT-M19b does: the core state as `GameState`, its fields in their old order; sim-core's `LedgerLine` as TST's old line when its currency is USD and its only dimension is `division_id`; a `(company, account, "USD")` key as `(company, account)`. Anything else raises. The fixture files are not touched.
   2. Proof of the mapping: on three saves (seed 42 at 2015, a 2039 integrator, a 2069 dynasty), three months each, `main`'s code and this branch give byte-identical digests; the golden snapshots pass untouched; a test shows that a non-USD line or an extra dimension raises.
   3. Sequencing: M61 (balance) is running and owns the engine's tunable files and fixtures. Sub-tasks 0 and 1 run now; nothing under `backend/tst/sim/` changes until `m61-done` exists, and the baseline is retaken from `main` at that point. `frontend/` is M64's and is not edited.
   4. sim-core 0.4 needs `times_over`, `ceil_div` and `SaveTooNewError`. They are raised on sim-core, not copied there; TST's thin modules stand until 0.4 ships.
   5. This ruling is recorded here. The merge carries `Milestone-Tag: m56-done`.

4. **Sub-task 0, first baseline** (`main` at `14d9565`, this container; it is retaken at `m61-done`, and that reading is the one the exit test uses). Collected tests: 3,377 in all; 3,217 not nightly, timing or weekly; 135 nightly; 13 timing; 19 weekly. `make check-timing` alone: 7 passed and 2 skipped (the 2069 and 2100 guards need `make timing-saves`, about an hour each; they are built at `m61-done`), 8 min 25 s:

   | guard | reading |
   | --- | --- |
   | T8: a 2039 turn with the full world | 569 ms (540 ms without the world) |
   | after buying Apple (kept as a brand) | median 544 ms, blocks 522 / 548 / 544 |
   | after buying Facebook (integrated) | median 760 ms, blocks 760 / 749 / 774 |
   | 120 product turns | median 596 ms, blocks 607 / 566 / 596 |

5. **Sub-task 1, the currency spike: the currencies map, through the approved recorded form.** `tools/m56_currency_spike.py` played M30's nine runs (three strategies × seeds 1–3) for 120 months on today's engine. After every month it hashed the state and balances three ways: today's digest; the same values carried in sim-core 0.3's types (balances keyed `(company, account, "USD")`, personal-book lines as sim-core's `LedgerLine` with `division_id` in `dims`); and those sim-core values read through decision 3's recorded form. It also posted every captured posting through both `apply_entries`, TST's and sim-core's on TST's two-book `Chart`.

   | reading | result |
   | --- | --- |
   | today's digest against the fixture | equal, every month of every run (1,000 months; `research_heavy/2` ends its game at month 31, as recorded) |
   | sim-core's types, no mapping | differ from month 0 in all nine runs (the cut the brief predicted) |
   | sim-core's types, recorded form | equal to the fixture in every month of every run |
   | balances after every posting, TST's against sim-core's | equal, every posting |
   | a EUR line, an extra dimension, a non-division dimension, a EUR balance | each raises |
   | `apply_entries` time, 120 months, a run | TST 84–98 ms, sim-core 199–367 ms: about 1–2 ms a month more (the `Chart` check on every line), small against the 1,000 ms rule; sub-task 4 measures it in `check-timing` |

   **Decision:** sim-core's balances keyed by currency are adopted (scope item 4 in full), with every line in `"USD"`. M54's translation stays TST's: the rate indexes and translated prices and costs of ADR-0025 are unchanged. TST does not import `simcore.kernel.currency`, which is for currencies actually held (SC-0013 decision 5); nothing is cut. **Gap:** no month of these runs had a personal-book line or a line with a division (M30's scripts found no founder wealth entries and no divisions), so those two paths of the recorded form were tested only with constructed values. Decision 3's three saves (a 2069 dynasty game has a founder's personal book) and unit tests on each path close that before merging.

6. **Sequencing amended (Reece, 2026-11-29).** M61 has not started: there is no M61 brief, branch or tag, and `main` is still `14d9565`. M56 therefore proceeds now from `main` at `14d9565`, and decision 4's reading is the final baseline, with the late saves added. M56 changes no result, so M61 branches from `main` after `m56-done`, or merges it if it starts first. M56 still edits neither `frontend/` nor any balance key, data file or balance fixture. This replaces decision 3's item 3 as to timing; the rest of decision 3 stands.

7. **One line of an applied migration changed (Reece, 2026-11-29).** Sub-task 3's first CI run failed every save-upgrade test: `migrations/versions/0023_geo.py` imports `BP_DENOMINATOR` from the deleted `tst.sim.money` (a function-local import used when an old save is upgraded). Reece approved changing that one line to `from simcore.kernel.money import BP_DENOMINATOR`: the same constant (10,000), so neither the schema nor the data the migration writes changes. The same run found three tools (`e2e_m38_save.py`, `m8_targets.py`, `m9_targets.py`) and one test with imports the codemod missed. `test_m56_kernel.py::test_nothing_imports_a_deleted_kernel_copy` now scans the engine, tests, migrations and tools. Migration `0009_finance.py` builds a `GameState(...)` by keyword, so sub-task 5 keeps that constructor.

8. **The PM ruling's proof, after sub-task 4.** The saves were built from `main` at `14d9565` in their own worktree, under `/home/user/m56-saves` (not committed): seed 42 at January 2015 (`tools/v6_save.py --strategy full_integrator --turns 60 --seed 42`); the integrator at January 2039 (`--strategy integrator --turns 348 --seed 1`; at December 2039 a standard campaign has ended and cannot play on); M60's 2069 dynasty save (`make timing-save-2069`). `tools/m56_proof.py` copies a save, plays three months through the save path, and prints the digest of the state and balances read back from it before each month and after each:

   | save | digests (4 each) | `main` vs branch |
   | --- | --- | --- |
   | 2015, seed 42 | `b174f5c1…`, `ed23c763…`, `e21861a8…`, `1baa7dc3…` | identical |
   | 2039 integrator | `f8575fe2…`, `92a92542…`, `056b6cdb…`, `4bf94067…` | identical |
   | 2069 dynasty | `9623e4c2…`, `7ca1b2ca…`, `c29fb4c8…`, `0881a859…` | identical |

   None of the three holds a personal-book entry. `tools/m56_personal_proof.py` credits a founder's personal book, as M26's scripts do, and digests twelve months of `research_heavy` on seed 1: identical on `main` and the branch, with the two-line personal entry present every month. The proof is repeated at the close, on the final branch.

9. **Sub-tasks 2-3 as built.** `tst/sim/rng.py` holds TST's 55 own rows (`OWN_ROWS`) and builds `TABLE`; `RngFactory` is sim-core's on it; `STREAM_IDS` keeps TST's names (core ones under TST's names, `board` for 17), so every caller is unchanged. `tst/sim/money.py` and `dmath.py` are deleted (codemod over 261 files); `tests/unit/test_m56_kernel.py` catches a copy of any kernel function by its body (not its name: pharma's own `cents(real_usd, balance)` is not money's) and any import of the deleted modules anywhere in the repository. The nine generic errors are sim-core's classes (same codes); TST's 80 others subclass sim-core's `SimError`.
10. **Sub-task 4 as built.** `tst/sim/ledger.py` keeps TST's account codes and adds `CHART`, `ledger_line(account, amount, division_id)` and `division_of(line)`; `LedgerEntry` is a subclass of sim-core's that keeps TST's construction-time refusal of a 9xxx line in a company entry (`test_m24_founder.py` tests it), with `transfer` typed as TST's. Every `LedgerLine(...)` call in `tst/` became `ledger_line(...)` (a third positional argument would otherwise have been read as the currency), `company_id=` became `entity_id=`, and balance keys gained `USD`; mypy found every site in `tst/`. Tests and tools are not type-checked, so their two-part keys were found by pattern and every remaining one reviewed; reads of `entry.company_id` fail loudly, so none could pass vacuously.
11. **Sub-task 5 as built: 45 groups.** GameState's 224 fields after the turn are 45 frozen sub-state classes, one per system as its fields are grouped in the file (`save`, `companies`, `people`, `org`, `products`, `finance`, `rivals`, `events`, `executives`, `automation`, `macro`, `regions`, ..., `media`, `government`, `ids`), registered in `SUBSTATES`. `GameState` subclasses sim-core's `CoreState`; `meta` is derived from `save_meta` and `mode` (`core_meta`); reads are C-level properties (`attrgetter("_g_<group>.<field>")`); writes are `state.evolve(**changes)` (typed by a `TypedDict`; 594 call sites rewritten from `replace(state, ...)` by a codemod over mypy's list), TST's `replace`, or `dataclasses.replace` (the CoreState form routes field changes to their groups, so callers that build changes as a mapping keep working). The keyword constructor is unchanged, so migration `0009_finance.py` and the mappers build states as before. The recorded field order is pinned by `tests/fixtures/m56_state_fields.json`, taken from `main`.
12. **Sub-task 6 as built: 72 steps, not 92.** The plan counted 92 phase imports at `3da2f5b`. A step is cut wherever the context is fully committed; calls whose logs are filed together at the end (phase 1's notices, offers and rounds; phases 3, 8, 9, 10 and 11, each one unit) stay one step, so no entry or log changes order. Values that cross a cut (phase 2's approaches, phase 5's markets outcome, phase 7's early logs, phase 12's threaded state) travel in `TurnContext.scratch`. The twelve ADR-0006 phase functions remain (each runs its slot), so `PHASES`, `test_turn_order.py` and the profiler are unchanged. The frozen order is `tests/fixtures/m56_phase_order.json`.
13. **Sub-tasks 7-8 as built.** `tst/db/session.py`, `backup.py` and `migrate.py` are bindings of `simcore_db` (TST's fsync switch `TST_SQLITE_SYNC`, suffix `.tst.sqlite`, migrations folder); `TstMigrator` keeps M57r-B's `SaveTooNewError` and routes `head_revision` through the module function, as callers and tests replace it. `tst/llm/` binds `simcore_llm`: TST keeps its text kinds, move names, its classify schema (sent with each classify prompt, in its own order), the story text kinds (`coo`, `explain`, `letter`) and the mock's COO answer. The golden `--update-golden` option comes from `simcore_testing.plugin`; the stream call-site check is `simcore_testing.call_sites` with `allow_passed_in=False`.
14. **Cut: sim-core's purity scanner and money guard.** Sim-core's purity scanner bans `threading` with no allow-list, and TST's engine guards its derived-value memo with a `threading.Lock` (`state.py`, M30); its money guard predates M57r-A (no `times_over` or `round_half_even` as exact calls, none of review 10's seventeen money aliases). Adopting either would flag correct code or weaken TST's guard, so TST keeps both and they are listed for 0.4.
15. **Turn time.** CI's `check (timing)` (same saves, its own runner) passed on every push: after sub-task 4, the 2069 month's median was 772 ms raw (665 ms adjusted, worst 862 ms) and 2039's T8 432 ms; after sub-tasks 5-6 (Python properties), 874 ms raw (698 adjusted) and 477 ms, on a runner 8% slower by its own workload (×1.25 against ×1.16). The read properties were then moved to C getters; the close-out reading is below. This container's own timing readings are too noisy to judge: `main` fails both late-save guards here (adjusted worst 1,142 ms for 2069 and 1,379 ms for 2100), while its raw 2069 medians were 999 ms on `main`, 1,029 ms after sub-task 4 and 1,016 ms after sub-tasks 5-6.

16. **Shard 3 and the durations file.** On `232aff45` every test passed but `check (shard 3/4)` was cancelled at its 30-minute limit. The engine was not slower: 36 months' CPU here was 11.7 s on `main`, after sub-task 4 and at the head, and a save-heavy test pair 87 s on both. The cause was the split: M56's 122 new test ids were missing from `tests/durations.json`, so each counted at the 33.6 s mean (about 4,100 s of weight that does not exist), and the heavy tests moved. A full `make test-durations` could not finish here (two attempts stopped at the session's two-hour limit, at 30% and 46%), so only M56's own ids were measured (`--durations-out`, `-n 4`: 10.8 s together) and added; no other entry changes. The guard's model then predicts every shard about 4.5 minutes lighter. The 226 other ids missing from the file (M47 to M57r) were missing on `main` too and are left to the next nightly refresh (`docs/ci.md`, rebalancing step 1). No job limit was changed.

17. **The proof at the close.** Repeated on the final branch (`a24e488f`) with `tools/m56_proof.py` on the three saves and `tools/m56_personal_proof.py`: every digest is identical to `main`'s reading in decision 8.

## Tests changed

Beyond import swaps and the constructor's field name (`company_id=` to `entity_id=` in `LedgerEntry`):

- **Balance keys** gained `"USD"` (dict literals, lookups, `for (company, account, _currency)` unpacking) in about 110 test files and 30 tools: the same assertions on the same values, in the three-part key.
- **`entry.company_id` reads** became `entry.entity_id` (about 40 sites in tests, 6 in tools).
- `tests/property/test_ledger.py::test_apply_entries_does_not_mutate_input`: the expected balances are keyed by currency.
- `tests/property/test_m36p_exact_money.py::test_fast_state_replace_is_dataclasses_replace`: `dataclasses.replace` no longer takes GameState's fields, so the reference is the recorded keyword constructor with the changes, `GameState(**{**state_fields(state), ...})`, compared field by field with `is` as before, plus `evolve` and a turn-only `dataclasses.replace`.
- `tests/unit/test_rng_call_sites.py`: a stream name held in a module variable now reads sim-core's exact message ("must be a literal or a parameter"); a new case shows a passed-in name is still refused ("must be a string literal").
- `tests/integration/test_persistence.py::test_a_failed_backup_is_logged_and_the_month_stays_played`: the failing backup is patched where the backup thread now calls it (`simcore_db.backup.periodic_backup`); the stand-in accepts the `suffix` keyword sim-core passes.
- `tests/integration/test_m57r_b_saves.py`: clears the at-head memo where it now lives (`migrate.MIGRATOR._at_head`).
- `tests/conftest.py`: `--update-golden` comes from `simcore_testing.plugin`.
- `tests/unit/test_m33_equipment.py`: its stand-in state was built with `GameState.__new__` and `object.__setattr__` on two fields, which a state of grouped sub-states cannot hold; it now builds a real `GameState` with the same two fields. The assertions are unchanged.
- `tests/balance/test_balance_smoke.py`: unpacks the three-part balance key.

## For sim-core 0.4 (filled in as found)

Raised on sim-core as [Reece77/Sim-core#2](https://github.com/Reece77/Sim-core/issues/2) (decision 3, item 4):

- `money.times_over(amount, divisor, *rates)` and `money.ceil_div` (TST M57r-A).
- `Migrator.ensure_current` refusing a save from a newer build (`SaveTooNewError`, TST M57r-B item 34).
- `simcore_testing.purity.find_violations` taking allowed modules (TST's engine uses `threading.Lock` for its memo; decision 14).
- `simcore_testing.money_guard` brought up to TST's M57r-A guard: `times_over` and `round_half_even` as exact calls, and review 10's seventeen money aliases (decision 14).
