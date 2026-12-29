# Root tasks. Recipes avoid shell-specific syntax so they run under sh and cmd.exe.

.PHONY: weekly-play weekly-v4-a weekly-v4-b weekly-v4-c weekly-pooled weekly-v4-systems weekly-m43-a1 weekly-m43-a2 weekly-m43-b1 weekly-m43-b2 weekly-m43-c1 weekly-m43-c2 weekly-m43-d1 weekly-m43-d2 weekly-m43-d3 weekly-m43-d4 weekly-m43-t6 weekly-v6-strategies weekly-v6-s1-4 weekly-v6-s5-8 weekly-v6-s9-12 weekly-v6-s13-16 weekly-v6-s17-20 weekly-v1 weekly-v5 weekly-v6 weekly-v3-shocks weekly-v3-integration weekly-v3-long weekly-v6-integrator weekly-m37 weekly-m45 weekly-m52 weekly-m52-2100 weekly-m27b weekly-m78 check-timing timing-saves timing-save-2069 timing-save-2100 check check-fast playtest quickstart-saves check-ci-1 check-ci-2 check-ci-3 check-ci-4 check-ci-5 check-ci-6 check-ci-7 check-ci-8 check-ci-9 check-ci-10 check-ci-11 check-ci-12 balance nightly nightly-ci check-durations-ci test-durations check-backend check-backend-fast check-frontend check-api dev gen-api golden fmt e2e e2e-shard record-fixture weekly-v2-table m46-lift m46-board-trace

check: check-backend check-api check-frontend check-timing

# CI's twelve matrix jobs (.github/workflows/check.yml; M71r-B, eleven from M67r-B, four from M59): CI-internal targets, not
# commands to run by hand. Together with `check-timing` (CI's own job) they are `make check`
# without the `nightly` tests (long statistical balance runs; .github/workflows/nightly.yml runs
# them). Backend tests are split by measured duration (tests/durations.json; refresh with `make
# test-durations`); lint and types, the API sync and the front end take a shard each.
CHECK_CI_TESTS = cd backend && uv run pytest -q -n auto -m "not nightly and not timing and not weekly" --shard
check-ci-1:
	cd backend && uv run ruff check . && uv run ruff format --check . && uv run mypy
	$(CHECK_CI_TESTS) 1/12

check-ci-2: check-api
	$(CHECK_CI_TESTS) 2/12

check-ci-3: check-frontend
	$(CHECK_CI_TESTS) 3/12

check-ci-4:
	$(CHECK_CI_TESTS) 4/12

check-ci-5:
	$(CHECK_CI_TESTS) 5/12

check-ci-6:
	$(CHECK_CI_TESTS) 6/12

check-ci-7:
	$(CHECK_CI_TESTS) 7/12

check-ci-8:
	$(CHECK_CI_TESTS) 8/12

check-ci-9:
	$(CHECK_CI_TESTS) 9/12

check-ci-10:
	$(CHECK_CI_TESTS) 10/12

check-ci-11:
	$(CHECK_CI_TESTS) 11/12

check-ci-12:
	$(CHECK_CI_TESTS) 12/12

# The turn-time budgets (marker `timing`, 1.0 s a turn): alone, without xdist, after the parallel
# suite, so they measure on an otherwise idle machine (M14, product manager 2026-11-06). CI runs
# this alone on its own runner, as the job `check (timing)` (M59).
# M60: with the late v6 saves when `make timing-saves` (CI: the timing-saves workflow's cache)
# has built them in TIMING_SAVE_DIR; without them their two guards skip.
TIMING_SAVE_DIR ?= /tmp/tst-timing
TIMING_2069 = $(wildcard $(TIMING_SAVE_DIR)/m60_2069.tst.sqlite)
TIMING_2100 = $(wildcard $(TIMING_SAVE_DIR)/m60_2100.tst.sqlite)
check-timing:
	cd backend && $(if $(TIMING_2069),TST_M60_2069_SAVE=$(abspath $(TIMING_2069))) $(if $(TIMING_2100),TST_M60_2100_SAVE=$(abspath $(TIMING_2100))) uv run pytest -q -n 0 -m "timing and not weekly"

# M60: the two late saves check-timing's guards time (an hour each to build): January 2069, M37's
# dynasty game whose player also runs the v6 industries, and December 2100, M52's sandbox
# continuation (seed 1).
timing-saves: timing-save-2069 timing-save-2100
timing-save-2069:
	uv run --project backend python tools/v6_save.py $(TIMING_SAVE_DIR) m60_2069_base --strategy full_integrator --turns 708 --length dynasty --children 2,5
	uv run --project backend python tools/profile_m60_v6_arm.py $(TIMING_SAVE_DIR)/m60_2069_base.tst.sqlite $(TIMING_SAVE_DIR)/m60_2069.tst.sqlite
	rm -f $(TIMING_SAVE_DIR)/m60_2069_base.tst.sqlite*
timing-save-2100:
	uv run --project backend python tools/m52_save.py $(TIMING_SAVE_DIR) m60_2100 --seeds 1 --save-only
	uv run --project backend python -c "import sqlite3, sys; sqlite3.connect(sys.argv[1]).execute('PRAGMA wal_checkpoint(TRUNCATE)')" $(TIMING_SAVE_DIR)/m60_2100.tst.sqlite

# The balance runner (docs/balance-targets.md): 4 strategies x 10 seeds x 120 turns plus steady on
# easy and hard, one table of targets. Exits 1 if a pass/fail target (T1-T3) fails.
balance:
	uv run --project backend python tools/balance_runner.py

# The long statistical tests, including the balance targets in full (CI: nightly).
nightly:
	cd backend && uv run pytest -q -n auto -m "nightly and not weekly" -s

# CI's nightly matrix (M10d; six shards from M46; M59b: ten, each in two parts): shard SHARD of
# NIGHTLY_SHARDS (backend/tests/nightly_shards.py). The shard's pooled tests (their own process
# pool) run one at a time with the whole runner, then its single-core tests run under xdist
# (tools/nightly_shard.py); each test's seconds and CPU seconds go to DURATIONS_OUT.
NIGHTLY_SHARDS ?= 10
nightly-ci:
	uv run --project backend python tools/nightly_shard.py $(SHARD) $(NIGHTLY_SHARDS) $(if $(DURATIONS_OUT),--times-out $(DURATIONS_OUT))

# M59: the nightly's measurement of the `check` tests, shard SHARD of four, each test's
# duration written to DURATIONS_OUT (tools/ci_durations.py merges the shards).
check-durations-ci:
	$(CHECK_CI_TESTS) $(SHARD)/4 --durations-out $(DURATIONS_OUT)

# The v2 30-year targets (M15a, formulas.md 30.7; CI: .github/workflows/weekly.yml, Sundays):
# V1 over 30 seeds, V5's runs to December 2039, and V6's turn time on a 2039 stage-4 save.
V6_SAVE_DIR ?= /tmp/tst-v6
weekly-v1to4:
	cd backend && uv run pytest -q -n auto -s -m weekly tests/balance/test_v2_balance.py::test_v1_to_v4_ten_years
# M46: V1-V4's ten-year table printed (the pytest test's table stays in its xdist worker)
weekly-v2-table:
	uv run --project backend python tools/v2_targets.py --runs
weekly-v1:
	uv run --project backend python tools/v2_targets.py --seeds-30
weekly-v5:
	uv run --project backend python tools/v2_targets.py --long --runs
weekly-v6:
	uv run --project backend python tools/v6_save.py $(V6_SAVE_DIR) v6
	cd backend && TST_V6_SAVE=$(V6_SAVE_DIR)/v6.tst.sqlite uv run pytest -q -n 0 -s -m weekly tests/integration/test_v6_perf.py tests/integration/test_m30_perf.py  # M60: every month under 1,000 ms runner-adjusted (Reece's rule)

# M23b's v3 targets (tst.balance.v3; CI: weekly.yml): the chain's shocks, 20 years of the v2
# and v3 founder-played strategies (integration pays), the v3 scripts to December 2039, and V6
# extended on a 2039 full_integrator save.
weekly-v3-shocks:
	cd backend && uv run pytest -q -n 0 -s -m weekly tests/balance/test_v3_balance.py::test_v3_shocks
weekly-v3-integration:
	cd backend && uv run pytest -q -n 0 -s -m weekly tests/balance/test_v3_balance.py::test_v3_integration_thirty_years
weekly-v3-long:
	cd backend && uv run pytest -q -n 0 -s -m weekly tests/balance/test_v3_balance.py::test_v3_chain_thirty_years
weekly-m27b:
	cd backend && uv run pytest -q -n 0 -s -m weekly tests/balance/test_m27b_balance.py
# M78 (72.6 targets 1 to 3): every capital-heavy order played with and without, seeds 1-10.
weekly-m78:
	cd backend && uv run pytest -q -n 0 -s -m weekly tests/balance/test_m78_balance.py
weekly-v6-integrator:
	uv run --project backend python tools/v6_save.py $(V6_SAVE_DIR) v6i --strategy full_integrator
	cd backend && TST_V6_SAVE=$(V6_SAVE_DIR)/v6i.tst.sqlite uv run pytest -q -n 0 -s -m weekly tests/integration/test_v6_perf.py tests/integration/test_m30_perf.py  # M60: every month under 1,000 ms runner-adjusted (Reece's rule)

# M46: re-record a long state fixture on CI and print it to the log (tools/record_state_fixtures.py;
# FIXTURE m30, m32, m37 or m45). Dispatch weekly.yml with parts ["record-fixture FIXTURE=m30", ...].
record-fixture:
	uv run --project backend python tools/record_state_fixtures.py $(FIXTURE)

# M46: M27a's 40.10 targets and M46's target with balance overrides (SET=key=value,key=value),
# and the V6 save's board through 2042 (tools/m46_lift_sweep.py, tools/m46_board_trace.py)
m46-lift:
	uv run --project backend python tools/m46_lift_sweep.py $(SET)
m46-board-trace:
	uv run --project backend python tools/m46_board_trace.py $(SET)

# M45 (sub-task 1): M37's dynasty game on seeds 1-3 for 720 months, every month's full-state
# digest against the one recorded before any M45 change (tests/fixtures/m45_dynasty_hashes.json).
weekly-m45:
	cd backend && uv run pytest -q -n 3 -s -m weekly tests/balance/test_m45_state_cache.py

# M37 (52.5 target 5): a full_integrator dynasty save with a family to January 2069 (708
# months), then its 2069 months under 1,000 ms runner-adjusted each (M60) and the save under 400 MB.
weekly-m37:
	uv run --project backend python tools/v6_save.py $(V6_SAVE_DIR) m37 --strategy full_integrator --turns 708 --length dynasty --children 2,5
	cd backend && TST_M37_SAVE=$(V6_SAVE_DIR)/m37.tst.sqlite uv run pytest -q -n 0 -s -m weekly tests/integration/test_m37_perf.py

# M52 (66.4 target 4): M45's dynasty game continued in sandbox to December 2100 on seeds 1-3 (no
# error, every integer within int64, the 2100 economy 1,000x below it), then seed 1's save's 2101
# months under 1,000 ms runner-adjusted each (M60).
# M57r-B (review 10 item 27): the tool exits 1 on an error, an integer past int64 or a miss
# beyond its known-miss bound, and weekly-m52-2100 asserts target 4 itself (pytest).
weekly-m52:
	uv run --project backend python tools/m52_save.py $(V6_SAVE_DIR) m52
	cd backend && TST_M52_SAVE=$(V6_SAVE_DIR)/m52.tst.sqlite uv run pytest -q -n 0 -s -m weekly tests/integration/test_m52_perf.py
weekly-m52-2100:
	cd backend && uv run pytest -q -n 0 -s -m weekly tests/balance/test_m52_balance.py::test_66_4_target_4_sandbox_to_2100

# M59b: CI plays the long v4 and v5 shards' runs in two jobs each (weekly.yml's `play` jobs:
# `make weekly-play MODULE=v4 SEEDS=1-10 PART=1/2` saves every second run of the shard's plan to
# $(V4_OUT)/play-v4-1-10-1of2.json; tools/weekly_play.py), and the shard's own target then judges
# them: PLAYED passes the saved files as TST_V4_LOAD / TST_V5_LOAD when there are any, so locally,
# with none, each target plays its runs itself as before.
PLAYED = $(if $(wildcard $(1)/play-$(2)-$(3)-*.json),$(4)="$(wildcard $(1)/play-$(2)-$(3)-*.json)")
PLAY_OUT = $(if $(filter v4,$(MODULE)),$(V4_OUT),$(V5_OUT))
weekly-play:
	uv run --project backend python tools/weekly_play.py $(MODULE) --seeds $(SEEDS) --part $(PART) --out $(PLAY_OUT)/play-$(MODULE)-$(SEEDS)-$(subst /,of,$(PART)).json

# M35b's v4 targets (tst.balance.v4; CI: weekly.yml): the four v4 scripts and every comparison
# played to December 2039, in three seed shards (each saves its runs: tools/v4_targets.py --load
# combines them), and T5's own targets of M31-M34 on the combined code.
V4_OUT ?= /tmp/tst-v4
weekly-v4-a:
	mkdir -p $(V4_OUT) && cd backend && TST_V4_SEEDS=1-10 $(call PLAYED,$(V4_OUT),v4,1-10,TST_V4_LOAD) TST_V4_SAVE=$(V4_OUT)/v4-1-10.json uv run pytest -q -n 0 -s -m weekly tests/balance/test_v4_balance.py
weekly-v4-b:
	mkdir -p $(V4_OUT) && cd backend && TST_V4_SEEDS=11-20 $(call PLAYED,$(V4_OUT),v4,11-20,TST_V4_LOAD) TST_V4_SAVE=$(V4_OUT)/v4-11-20.json uv run pytest -q -n 0 -s -m weekly tests/balance/test_v4_balance.py
weekly-v4-c:
	mkdir -p $(V4_OUT) && cd backend && TST_V4_SEEDS=21-30 $(call PLAYED,$(V4_OUT),v4,21-30,TST_V4_LOAD) TST_V4_SAVE=$(V4_OUT)/v4-21-30.json uv run pytest -q -n 0 -s -m weekly tests/balance/test_v4_balance.py
# V4.T1, V5.T1 and I3 on seeds 1-30 together (Reece, 2026-12-28), judged on the runs the shards
# played: CI's play files, or the files the shards' own targets saved. It plays nothing itself.
weekly-pooled:
	cd backend && TST_V4_LOAD="$(or $(wildcard $(V4_OUT)/play-v4-*.json),$(wildcard $(V4_OUT)/v4-*.json))" TST_V5_LOAD="$(or $(wildcard $(V5_OUT)/play-v5-*.json),$(filter-out $(V5_OUT)/v5-dynasty-%,$(wildcard $(V5_OUT)/v5-*.json)))" uv run pytest -q -n 0 -s -m weekly tests/balance/test_pooled_balance.py
weekly-v4-systems:
	uv run --project backend python tools/m31_targets.py
	uv run --project backend python tools/m32_targets.py
	uv run --project backend python tools/m33_targets.py
	uv run --project backend python tools/m34_targets.py

# M43's v5 targets (tst.balance.v5; CI: weekly.yml): every strategy since v1 played to December
# 2039 in three seed shards, and the v5 strategies with a family to December 2069; each saves
# its runs (tools/v5_targets.py --load combines them).
V5_OUT ?= /tmp/tst-v5
# five seeds a 30-year job and two or three a dynasty job: a 10-seed shard ran past GitHub's
# job limit on the real-listings IPO floor (M43)
weekly-m43-a1:
	mkdir -p $(V5_OUT) && cd backend && TST_V5_SEEDS=1-5 $(call PLAYED,$(V5_OUT),v5,1-5,TST_V5_LOAD) TST_V5_SAVE=$(V5_OUT)/v5-1-5.json uv run pytest -q -n 0 -s -m weekly tests/balance/test_v5_balance.py
weekly-m43-a2:
	mkdir -p $(V5_OUT) && cd backend && TST_V5_SEEDS=6-10 $(call PLAYED,$(V5_OUT),v5,6-10,TST_V5_LOAD) TST_V5_SAVE=$(V5_OUT)/v5-6-10.json uv run pytest -q -n 0 -s -m weekly tests/balance/test_v5_balance.py
weekly-m43-b1:
	mkdir -p $(V5_OUT) && cd backend && TST_V5_SEEDS=11-15 $(call PLAYED,$(V5_OUT),v5,11-15,TST_V5_LOAD) TST_V5_SAVE=$(V5_OUT)/v5-11-15.json uv run pytest -q -n 0 -s -m weekly tests/balance/test_v5_balance.py
weekly-m43-b2:
	mkdir -p $(V5_OUT) && cd backend && TST_V5_SEEDS=16-20 $(call PLAYED,$(V5_OUT),v5,16-20,TST_V5_LOAD) TST_V5_SAVE=$(V5_OUT)/v5-16-20.json uv run pytest -q -n 0 -s -m weekly tests/balance/test_v5_balance.py
weekly-m43-c1:
	mkdir -p $(V5_OUT) && cd backend && TST_V5_SEEDS=21-25 $(call PLAYED,$(V5_OUT),v5,21-25,TST_V5_LOAD) TST_V5_SAVE=$(V5_OUT)/v5-21-25.json uv run pytest -q -n 0 -s -m weekly tests/balance/test_v5_balance.py
weekly-m43-c2:
	mkdir -p $(V5_OUT) && cd backend && TST_V5_SEEDS=26-30 $(call PLAYED,$(V5_OUT),v5,26-30,TST_V5_LOAD) TST_V5_SAVE=$(V5_OUT)/v5-26-30.json uv run pytest -q -n 0 -s -m weekly tests/balance/test_v5_balance.py
weekly-m43-d1:
	mkdir -p $(V5_OUT) && cd backend && TST_V5_SEEDS=1-3 TST_V5_DYNASTY=1 TST_V5_SAVE=$(V5_OUT)/v5-dynasty-1-3.json uv run pytest -q -n 0 -s -m weekly tests/balance/test_v5_balance.py
weekly-m43-d2:
	mkdir -p $(V5_OUT) && cd backend && TST_V5_SEEDS=4-6 TST_V5_DYNASTY=1 TST_V5_SAVE=$(V5_OUT)/v5-dynasty-4-6.json uv run pytest -q -n 0 -s -m weekly tests/balance/test_v5_balance.py
weekly-m43-d3:
	mkdir -p $(V5_OUT) && cd backend && TST_V5_SEEDS=7-8 TST_V5_DYNASTY=1 TST_V5_SAVE=$(V5_OUT)/v5-dynasty-7-8.json uv run pytest -q -n 0 -s -m weekly tests/balance/test_v5_balance.py
weekly-m43-d4:
	mkdir -p $(V5_OUT) && cd backend && TST_V5_SEEDS=9-10 TST_V5_DYNASTY=1 TST_V5_SAVE=$(V5_OUT)/v5-dynasty-9-10.json uv run pytest -q -n 0 -s -m weekly tests/balance/test_v5_balance.py

# M43 T3 and T6, on demand (weekly.yml's `parts` input): each v5 system's targets on the combined
# code (one tool a job), and 54.4's economy (technology's share of world GDP) to December 2069
WEEKLY_M43_T3 := m38 m39 m40 m41 m42 m44
$(addprefix weekly-m43-t3-,$(WEEKLY_M43_T3)):
	uv run --project backend python tools/$(patsubst weekly-m43-t3-%,%,$@)_targets.py
weekly-m43-t3-m36:  # reads Settings().data_dir, relative to backend/
	cd backend && uv run python ../tools/m36_targets.py
weekly-m43-t6:
	uv run --project backend python tools/m43a_targets.py

# M57's v6 strategy targets (tst.balance.v6; CI: weekly.yml): the v6 strategies and v5's field to
# December 2039 on seeds 1-20 (V6_SEEDS picks a shard; tools/v6_targets.py --load combines saved
# runs), each run's company score at years 1 and 30.
V6_SEEDS ?= 1-20
V6_OUT ?= /tmp/tst-v6
weekly-v6-strategies:
	mkdir -p $(V6_OUT) && cd backend && TST_V6_SEEDS=$(V6_SEEDS) TST_V6_SAVE=$(V6_OUT)/v6-$(V6_SEEDS).json uv run pytest -q -n 0 -s -m weekly tests/balance/test_v6_balance.py
# CI: four seeds a job (19 strategies x 20 seeds is about 38 CPU-hours, past one job's limit);
# tools/v6_targets.py --load /tmp/tst-v6/*.json judges the combined 20 seeds
weekly-v6-s1-4:
	mkdir -p $(V6_OUT) && cd backend && TST_V6_SEEDS=1-4 TST_V6_SAVE=$(V6_OUT)/v6-1-4.json uv run pytest -q -n 0 -s -m weekly tests/balance/test_v6_balance.py
weekly-v6-s5-8:
	mkdir -p $(V6_OUT) && cd backend && TST_V6_SEEDS=5-8 TST_V6_SAVE=$(V6_OUT)/v6-5-8.json uv run pytest -q -n 0 -s -m weekly tests/balance/test_v6_balance.py
weekly-v6-s9-12:
	mkdir -p $(V6_OUT) && cd backend && TST_V6_SEEDS=9-12 TST_V6_SAVE=$(V6_OUT)/v6-9-12.json uv run pytest -q -n 0 -s -m weekly tests/balance/test_v6_balance.py
weekly-v6-s13-16:
	mkdir -p $(V6_OUT) && cd backend && TST_V6_SEEDS=13-16 TST_V6_SAVE=$(V6_OUT)/v6-13-16.json uv run pytest -q -n 0 -s -m weekly tests/balance/test_v6_balance.py
weekly-v6-s17-20:
	mkdir -p $(V6_OUT) && cd backend && TST_V6_SEEDS=17-20 TST_V6_SAVE=$(V6_OUT)/v6-17-20.json uv run pytest -q -n 0 -s -m weekly tests/balance/test_v6_balance.py

test-durations:
	cd backend && uv run pytest -q -n auto --store-durations --durations=20

# Everything except the golden tests, for local iteration. `make check` (and CI) runs them all.
check-fast: check-backend-fast check-api check-frontend check-timing

check-backend:
	cd backend && uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q -n auto -m "not timing and not weekly"

check-backend-fast:
	cd backend && uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q -n auto -m "not timing and not weekly" --ignore=tests/golden

# Regenerates frontend/src/api and fails if the committed files differ (ADR-0009).
check-api:
	uv run --project backend python tools/check_generated.py

check-frontend:
	cd frontend && pnpm lint && pnpm typecheck && pnpm test

dev:
	uv run --project backend python tools/dev.py

gen-api:
	cd frontend && pnpm gen:api

golden:
	cd backend && uv run pytest tests/golden -q

fmt:
	cd backend && uv run ruff check --fix . && uv run ruff format .
	cd frontend && pnpm fmt

# Playwright smoke test; starts its own API and Vite servers on spare ports.
e2e:
	cd frontend && pnpm test:e2e

# CI's e2e matrix (M59): shard SHARD of E2E_SHARDS, split by measured file time
# (frontend/e2e/shard-reporter.ts). Together the shards are `make e2e`.
E2E_SHARDS ?= 4
e2e-shard:
	cd frontend && pnpm test:e2e --shard=$(SHARD)/$(E2E_SHARDS)

# The M7c agent playtest: a new game played for 120 months through the browser (out of `make e2e`).
playtest:
	cd frontend && pnpm exec playwright test -c playwright.playtest.config.ts

# Quick-start saves for playtests (M7c): steady at turn 36 and blitzscale at its first month of stage 3.
quickstart-saves:
	uv run --project backend python tools/quickstart_saves.py
