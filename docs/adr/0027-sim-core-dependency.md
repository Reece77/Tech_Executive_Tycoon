# ADR-0027: sim-core is a pinned dependency

**Status:** accepted (2026-12-08, recorded by M67r-A for review 11 #37; the decision is M56's, PM ruling 2026-11-29) · **Milestone:** M56 · **Amends:** ADR-0001 (dependency list)

## Context

M56 moved TST's pure kernel (seeded streams, integer-cent money and `dmath`, the ledger and chart, the phase registry, composable state, errors) and its persistence and LLM helpers onto **sim-core** (`Reece77/Sim-core`), the shared kernel of Reece's three games. No ADR recorded it: ADR-0001's dependency list does not name `simcore`, and review 11 (F44) found the gap.

## Decision

1. **`simcore[db,llm]` is a dependency of the backend,** pinned in `backend/pyproject.toml` to a **release tag** of `Reece77/Sim-core` (`v0.3.0` at M56, `v0.6.0` from M67r-A) and locked in `uv.lock`. A test fails on any pin that is not a tag. It joins ADR-0001's list; its own dependencies are within that list (numpy, pydantic; SQLAlchemy and Alembic in `db`; anthropic in `llm`).
2. **What lives there:** `simcore.kernel` (streams and `RngFactory`, money and `dmath`, the ledger, chart and balances, errors, calendar helpers), `simcore.state` (`CoreState` and registered sub-states), `simcore.turn` (the phase registry); `simcore_db` (sessions, migrations helpers, backups, the turn transaction and write lock) and `simcore_llm` (adapters, settings, prompt allowlist); `simcore_testing` for guards. TST keeps its content: account codes, its two-book chart, every game system, its data and balance.
3. **Purity holds across the boundary.** `tst/sim/` may import `simcore` (pure) but never `simcore_db`, `simcore_llm` or `simcore_testing` (`tests/unit/test_sim_purity.py`, M67r-A). The money guard reads sim-core's float-returning functions as floats (`tests/money_guard.py`, M67r-A).
4. **sim-core is read-only from TST.** A bug there is reported to Reece for a sim-core session; TST never patches or shadows a sim-core module (a test fails on a shadow copy of money or `dmath`). Upgrading the pin is a milestone's own sub-task, and a release that changes any result is a minor version (sim-core SC-0011).
5. **Determinism is sim-core's contract.** Stream derivation and ids are sim-core's (SC-0002) on TST's stream table (`tst/sim/rng.py`, ADR-0013); a pin upgrade must leave TST's golden snapshots and state-cache digests unchanged unless the upgrade's milestone re-records them with the reason.

## Consequences

- A change to the kernel is made once, in sim-core, and reaches TST, Partner Track and Plaza by their pins.
- TST's CI fetches sim-core by tag (public repository; no secret).
- The guards that M56 moved out of reach (money, purity) are widened to sim-core's code by M67r-A.
- M67r-A (decision 19) moved the pin to `v0.6.0` and constructs TST's factory with `exact=True` (SC-0020): every stream's normal and Poisson draws are the same bits on Windows and Linux, and `tests/unit/test_m35a_dmath.py` runs sim-core's draw guard over `tst/sim` and `tst/events`. `money_ext` and TST's `SaveTooNewError` are gone in favour of sim-core 0.5's.
