"""M59 sub-task 5: the CI shards stay inside their limits as tests are added.

From the measured durations (`tests/durations.json` for the backend, `frontend/e2e/durations.json`
for Playwright) and the matrix sizes and limits in `.github/workflows/check.yml` and `e2e.yml`,
predict each shard's job minutes. The slowest shard over 70% of its job's limit is a warning
(in the GitHub job summary and as a pytest warning); over 90% the test fails. Either way the
cure is a rebalance (`make test-durations`, the nightly's `e2e-durations.json`) or a fifth shard,
never a longer limit (docs/ci.md).

M59b: the nightly's shards too, from `tests/nightly_times.json`, the Makefile's NIGHTLY_SHARDS
and nightly.yml's limit (`tests/nightly_shards.py` splits them).

The backend split is tests/conftest.py's `shard_of`; the Playwright split is
frontend/e2e/shard-reporter.ts's `assignShards`, which `playwright_shards` below repeats (keep
the two in step).
"""

from __future__ import annotations

import json
import os
import re
import warnings
from pathlib import Path

import pytest
import yaml

from tests import nightly_shards
from tests.conftest import CHECK_TESTS, DURATIONS_FILE, NIGHTLY_LINKS, shard_of, shard_weight

REPO = Path(__file__).resolve().parents[3]
WORKFLOWS = REPO / ".github" / "workflows"
E2E_DIR = REPO / "frontend" / "e2e"
MAKEFILE = REPO / "Makefile"

WARN_SHARE = 0.70  # of the job's limit: a warning in the job summary
FAIL_SHARE = 0.90  # of the job's limit: the test fails

# Backend shard minutes on CI: CHECK_FIXED_MIN (setup, collection and xdist start) plus the
# shard's other work, plus CHECK_FACTOR x its weighted minutes (`shard_of`'s weights: duration +
# SHARD_OVERHEAD_S). Fitted on main's d6d61fb (two shards, 116.6 weighted minutes each, ran
# pytest in 28:56 and 28:55 on 2 workers; setup 0.4 and collection 1.3 minutes); refitted by
# M63 on the slowest of four shards of 63.7 weighted minutes each (m63-people's 66954607, CI
# run 47289044021: pytest 13:09, 24:21, at least 26:30 before the 30-minute cancel, 25:09; the
# tests that start their own process pools crowd a 2-core runner more than their local times say);
# refitted by M62 on CI-measured durations (the nightly's `durations` artifact, run 47327239452,
# committed as tests/durations.json): six shards split by the old file ran shard 4, 66.2 measured
# weighted minutes, for at least 28.3 minutes of pytest before the 30-minute cancel (CI run
# 47327241814), so eight shards (docs/ci.md step 3). M71r-B (review 12 R12-23) checked it on CI's
# measured job minutes: shards 4-11 of 29 complete 11-shard runs (2026-12-12 to 12-19, 36.4
# weighted minutes each) ran 12.2 minutes at the median and 17.3 at the 95th percentile, which
# gives (17.3 - 1.7) / 36.4 = 0.429: this factor. Shard 1's 83-95% came from a test that starts
# its own process pool (tests/conftest.py's POOLED_CHECK), which the prediction now weighs.
CHECK_FACTOR = 28.3 / 66.2
CHECK_FIXED_MIN = 1.7
CHECK_EXTRA_MIN = {1: 1.1, 2: 0.3, 3: 1.0}  # mypy and ruff; the API sync; the front end
# Nightly shard minutes on CI (M59b): NIGHTLY_FIXED_MIN (checkout, uv sync and two collections of
# the suite, one a part) plus the plan's predicted seconds (tests/nightly_shards.py).
NIGHTLY_FIXED_MIN = 3.0
# Playwright shard minutes on CI: E2E_FIXED_MIN (setup, Chromium, the three servers, teardown;
# main's d6d61fb spent 3.2 minutes outside its tests) plus the shard's summed file minutes.
E2E_FIXED_MIN = 3.2


def _job(workflow: str, job: str) -> tuple[int, int]:
    """(matrix size, timeout-minutes) of a workflow's sharded job."""
    spec = yaml.safe_load((WORKFLOWS / workflow).read_text())["jobs"][job]
    return len(spec["strategy"]["matrix"]["shard"]), int(spec["timeout-minutes"])


def verdict(name: str, minutes: list[float], limit: int) -> tuple[str, str]:
    """('ok' | 'warn' | 'fail', a line for the summary) for a job's predicted shard minutes."""
    worst = max(minutes)
    mean = sum(minutes) / len(minutes)
    share = worst / limit
    level = "fail" if share > FAIL_SHARE else "warn" if share > WARN_SHARE else "ok"
    line = (
        f"{name}: slowest shard {worst:.1f} of {limit} minutes ({share:.0%}), "
        f"slowest / mean {worst / mean:.2f}; shards " + ", ".join(f"{m:.1f}" for m in minutes)
    )
    return level, line


def _report(level: str, line: str) -> None:
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if level != "ok":
        text = f"{line}. Over {WARN_SHARE:.0%}: rebalance or add a shard (docs/ci.md)."
        if summary:
            with open(summary, "a") as f:
                f.write(f"**CI shard guard ({level})**: {text}\n\n")
        warnings.warn(text, stacklevel=2)
    assert level != "fail", line


def backend_minutes(nodeids: list[str], durations: dict[str, float], shards: int) -> list[float]:
    known = [durations[n] for n in nodeids if n in durations]
    default = sum(known) / len(known) if known else 1.0
    weight = [0.0] * shards
    for n, k in shard_of(nodeids, durations, shards).items():
        weight[k] += shard_weight(n, durations, default)
    return [
        CHECK_FIXED_MIN + CHECK_EXTRA_MIN.get(k + 1, 0.0) + CHECK_FACTOR * w / 60
        for k, w in enumerate(weight)
    ]


def playwright_shards(files: list[str], seconds: dict[str, float], total: int) -> dict[str, int]:
    """frontend/e2e/shard-reporter.ts's assignShards: heaviest first (ties by name), each to the
    lightest shard so far (ties: the lowest)."""
    known = [seconds[f] for f in files if f in seconds]
    fallback = sum(known) / len(known) if known else 1.0
    sums = [0.0] * total
    out: dict[str, int] = {}
    for f in sorted(files, key=lambda f: (-seconds.get(f, fallback), f)):
        k = min(range(total), key=lambda i: (sums[i], i))
        out[f] = k
        sums[k] += seconds.get(f, fallback)
    return out


def e2e_files() -> list[str]:
    return sorted(
        p.relative_to(E2E_DIR).as_posix()
        for p in E2E_DIR.rglob("*.spec.ts")
        if "playtest" not in p.relative_to(E2E_DIR).parts
    )


def playwright_minutes(files: list[str], seconds: dict[str, float], shards: int) -> list[float]:
    known = [seconds[f] for f in files if f in seconds]
    fallback = sum(known) / len(known) if known else 1.0
    sums = [0.0] * shards
    for f, k in playwright_shards(files, seconds, shards).items():
        sums[k] += seconds.get(f, fallback)
    return [E2E_FIXED_MIN + s / 60 for s in sums]


def test_check_shards_fit_their_limit(request: pytest.FixtureRequest) -> None:
    nodeids = request.config.stash.get(CHECK_TESTS, [])
    if len(nodeids) < 1000:
        pytest.skip("a partial run: the guard needs the whole `check` collection")
    shards, limit = _job("check.yml", "shard")
    durations = json.loads(DURATIONS_FILE.read_text())
    _report(*verdict("check", backend_minutes(nodeids, durations, shards), limit))


# M71r-B (review 12 R12-23): each check shard's job minutes as CI measured them, for the last
# runs of the current split (tools/ci_measure.py --check-out; docs/ci.md). The guard judges the
# slowest recorded shard as it judges the prediction; until MIN_MEASURED runs of the matrix's
# shard count are recorded (just after a shard is added), that is a warning.
CHECK_MEASURED = DURATIONS_FILE.parent / "check_shard_minutes.json"
MIN_MEASURED = 5


def measured_verdict(data: dict, shards: int, limit: int) -> tuple[str, str]:  # type: ignore[type-arg]
    runs = data.get("runs", []) if data.get("shards") == shards else []
    if len(runs) < MIN_MEASURED:
        return "warn", (
            f"check (measured): {len(runs)} CI runs of the {shards}-shard split recorded, "
            f"fewer than {MIN_MEASURED} (tools/ci_measure.py --check-out)"
        )
    slowest = [max(r["minutes"][k] for r in runs) for k in range(shards)]
    return verdict(f"check (measured on CI, slowest of {len(runs)} runs)", slowest, limit)


def test_check_shards_measured_on_ci_fit_their_limit() -> None:
    shards, limit = _job("check.yml", "shard")
    _report(*measured_verdict(json.loads(CHECK_MEASURED.read_text()), shards, limit))


def test_the_measured_guard_reads_shard_1s_real_minutes() -> None:
    """Review 12 R12-23's case: the prediction read 60% while shard 1 ran 25-28.5 minutes."""
    run = {"minutes": [28.5] + [15.0] * 10}
    assert measured_verdict({"shards": 11, "runs": [run] * 5}, 11, 30)[0] == "fail"
    run = {"minutes": [22.0] + [15.0] * 10}
    assert measured_verdict({"shards": 11, "runs": [run] * 5}, 11, 30)[0] == "warn"
    run = {"minutes": [18.0] + [15.0] * 10}
    assert measured_verdict({"shards": 11, "runs": [run] * 5}, 11, 30)[0] == "ok"
    assert measured_verdict({"shards": 11, "runs": [run] * 5}, 12, 30)[0] == "warn"
    assert measured_verdict({"shards": 11, "runs": [run] * 4}, 11, 30)[0] == "warn"


def test_a_pooled_test_weighs_more_and_shard_1_holds_less() -> None:
    from tests.conftest import POOLED_CHECK

    (pooled, factor), *_ = POOLED_CHECK.items()
    durations = {pooled: 600.0} | {f"t{i}": 30.0 for i in range(60)}
    nodeids = sorted(durations)
    plain = backend_minutes(nodeids, durations | {}, 3)
    with_pool = shard_of(nodeids, durations, 3)
    others_with_pooled = sum(1 for n, k in with_pool.items() if k == with_pool[pooled]) - 1
    assert factor > 1 and others_with_pooled < 60 / 3
    assert max(plain) == plain[with_pool[pooled]]


def nightly_job() -> tuple[int, int]:
    """(NIGHTLY_SHARDS, the nightly job's timeout-minutes); the matrix must list each shard."""
    shards = int(re.search(r"^NIGHTLY_SHARDS \?= (\d+)$", MAKEFILE.read_text(), re.M).group(1))  # type: ignore[union-attr]
    spec = yaml.safe_load((WORKFLOWS / "nightly.yml").read_text())["jobs"]["nightly"]
    parts = [p for p in spec["strategy"]["matrix"]["part"] if p.startswith("nightly-ci")]
    assert parts == [f"nightly-ci SHARD={k}" for k in range(1, shards + 1)], parts
    return shards, int(spec["timeout-minutes"])


def nightly_minutes(links: dict[str, list[str]], shards: int) -> list[float]:
    split = nightly_shards.plan(nightly_shards.groups(links), nightly_shards.load_times(), shards)
    return [NIGHTLY_FIXED_MIN + s / 60 for s in split.seconds]


def test_nightly_shards_fit_their_limit(request: pytest.FixtureRequest) -> None:
    links = request.config.stash.get(NIGHTLY_LINKS, {})
    if len(request.config.stash.get(CHECK_TESTS, [])) < 1000 or len(links) < 100:
        pytest.skip("a partial run: the guard needs the whole collection")
    shards, limit = nightly_job()
    _report(*verdict("nightly", nightly_minutes(links, shards), limit))


def test_every_nightly_test_has_a_measured_time(request: pytest.FixtureRequest) -> None:
    """A new nightly test counts as pooled, at the mean, until the nightly measures it: a
    warning; so is a time for a test that is gone."""
    links = request.config.stash.get(NIGHTLY_LINKS, {})
    if len(request.config.stash.get(CHECK_TESTS, [])) < 1000 or len(links) < 100:
        pytest.skip("a partial run: the guard needs the whole collection")
    times = nightly_shards.load_times()
    missing = sorted(n for n in links if n not in times)
    gone = sorted(n for n in times if n not in links)
    if missing or gone:
        _report("warn", f"nightly_times.json: no time for {missing}, times for removed {gone}")


def test_the_nightly_together_prefixes_still_name_tests(request: pytest.FixtureRequest) -> None:
    links = request.config.stash.get(NIGHTLY_LINKS, {})
    if len(links) < 100:
        pytest.skip("a partial run: the guard needs the whole collection")
    for prefix in nightly_shards.TOGETHER:
        assert sum(n.startswith(prefix) for n in links) >= 2, prefix


WEEKLY_TIMES = Path(__file__).resolve().parents[1] / "weekly_times.json"


def weekly_jobs() -> dict[str, int]:
    """Every job weekly.yml runs on its schedule, by its display name, with its limit."""
    jobs = yaml.safe_load((WORKFLOWS / "weekly.yml").read_text())["jobs"]
    out: dict[str, int] = {}
    parts = re.search(r"'(\[.*\])'", jobs["weekly"]["strategy"]["matrix"]["part"])
    assert parts is not None, "weekly.yml's default parts"
    for part in json.loads(parts.group(1)):
        out[f"weekly ({part})"] = int(jobs["weekly"]["timeout-minutes"])
    play = jobs["play"]["strategy"]["matrix"]
    for shard in play["shard"]:
        for part in play["part"]:
            out[f"weekly play ({shard} {part})"] = int(jobs["play"]["timeout-minutes"])
    for part in jobs["judge"]["strategy"]["matrix"]["part"]:
        out[f"weekly ({part})"] = int(jobs["judge"]["timeout-minutes"])
    out[jobs["pooled"]["name"]] = int(jobs["pooled"]["timeout-minutes"])
    return out


def test_weekly_jobs_fit_their_limit() -> None:
    """M59b: each weekly job's slowest measured minutes (tests/weekly_times.json, from
    tools/ci_measure.py --weekly-out) against its limit; a job without a time is a warning."""
    minutes = json.loads(WEEKLY_TIMES.read_text())
    jobs = weekly_jobs()
    missing = sorted(j for j in jobs if j not in minutes)
    if missing:
        _report("warn", f"weekly_times.json: no time for {missing}")
    limits = set(jobs.values())
    assert len(limits) == 1, limits
    timed = {j: minutes[j] for j in jobs if j in minutes}
    slowest = max(timed, key=lambda j: timed[j])
    _report(*verdict(f"weekly (slowest: {slowest})", list(timed.values()), limits.pop()))


def test_the_weekly_judges_are_the_played_shards() -> None:
    jobs = yaml.safe_load((WORKFLOWS / "weekly.yml").read_text())["jobs"]
    assert (
        jobs["judge"]["strategy"]["matrix"]["part"] == jobs["play"]["strategy"]["matrix"]["shard"]
    )
    seeds = {i["shard"]: i["seeds"] for i in jobs["play"]["strategy"]["matrix"]["include"]}
    make = MAKEFILE.read_text()
    for shard, lo_hi in seeds.items():  # the judge loads the files its play jobs save
        assert re.search(rf"^{shard}:\n\t.*SEEDS={lo_hi} \$\(call PLAYED,", make, re.M), shard


def test_e2e_shards_fit_their_limit() -> None:
    shards, limit = _job("e2e.yml", "shard")
    seconds = json.loads((E2E_DIR / "durations.json").read_text())
    _report(*verdict("e2e", playwright_minutes(e2e_files(), seconds, shards), limit))


def test_every_e2e_file_has_a_measured_time() -> None:
    """A new spec file counts as the mean file until the nightly measures it: a warning."""
    seconds = json.loads((E2E_DIR / "durations.json").read_text())
    files = e2e_files()
    missing = [f for f in files if f not in seconds]
    gone = [f for f in seconds if f not in files]
    if missing or gone:
        _report("warn", f"e2e/durations.json: no time for {missing}, times for removed {gone}")


@pytest.mark.parametrize(
    ("minutes", "level"),
    [
        ([10.0, 20.0, 21.0], "ok"),  # 70% of 30 exactly
        ([10.0, 21.1], "warn"),
        ([27.0, 20.0], "warn"),  # 90% exactly
        ([27.1, 20.0], "fail"),
    ],
)
def test_the_guard_warns_at_70_and_fails_at_90_percent(minutes: list[float], level: str) -> None:
    assert verdict("x", minutes, 30)[0] == level


def test_a_warning_reaches_the_job_summary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    with pytest.warns(UserWarning, match="rebalance"):
        _report(*verdict("check", [22.0, 10.0], 30))
    assert "CI shard guard (warn)" in summary.read_text()
    with pytest.raises(AssertionError), pytest.warns(UserWarning):
        _report(*verdict("check", [28.0, 10.0], 30))
    assert "CI shard guard (fail)" in summary.read_text()


def test_the_e2e_split_covers_every_file_once() -> None:
    files = e2e_files()
    seconds = json.loads((E2E_DIR / "durations.json").read_text())
    split = playwright_shards(files, seconds, 4)
    assert sorted(split) == files
    assert set(split.values()) == {0, 1, 2, 3}


T = nightly_shards.Times


def test_nightly_groups_join_shared_fixtures_and_together_prefixes() -> None:
    m37 = "tests/balance/test_m37_balance.py::"
    links = {
        "tests/a.py::t1": ["results"],
        "tests/a.py::t2": ["results"],
        "tests/a.py::t3": [],
        "tests/b.py::t1": ["results"],  # the same name in another file is another fixture
        f"{m37}test_52_5_target_1_x[standard]": [],
        f"{m37}test_52_5_target_1_y[dynasty]": [],
        f"{m37}test_52_5_targets_2_to_4": [],
    }
    g = nightly_shards.groups(links)
    assert g["tests/a.py::t1"] == g["tests/a.py::t2"] != g["tests/a.py::t3"]
    assert g["tests/b.py::t1"] != g["tests/a.py::t1"]
    assert g[f"{m37}test_52_5_target_1_x[standard]"] == g[f"{m37}test_52_5_target_1_y[dynasty]"]
    assert g[f"{m37}test_52_5_targets_2_to_4"] == f"{m37}test_52_5_targets_2_to_4"


def test_the_nightly_plan_runs_pooled_tests_alone_and_balances() -> None:
    links: dict[str, list[str]] = {f"tests/p{i}.py::t": [] for i in range(6)}
    links |= {f"tests/s{i}.py::t": [] for i in range(8)}
    links["tests/new.py::t"] = []
    times = {f"tests/p{i}.py::t": T(1000.0 + i, 3900.0) for i in range(6)}
    times |= {f"tests/s{i}.py::t": T(400.0, 390.0) for i in range(8)}
    split = nightly_shards.plan(nightly_shards.groups(links), times, 3)
    assert sorted(split.shard) == sorted(links)
    assert all(split.pooled[f"tests/p{i}.py::t"] for i in range(6))
    assert not any(split.pooled[f"tests/s{i}.py::t"] for i in range(8))
    assert split.pooled["tests/new.py::t"]  # unmeasured: pooled, at the mean
    # 6 pooled (6015 s) + one at the mean (~657 s) + 8 x 400 s over 4 workers, on 3 shards
    assert max(split.seconds) - min(split.seconds) < 1100
    assert split == nightly_shards.plan(nightly_shards.groups(links), times, 3)


def test_a_serial_file_stays_on_one_shard() -> None:
    links: dict[str, list[str]] = {f"tests/s.py::t{i}": [] for i in range(8)}
    times = {n: T(100.0, 100.0) for n in links}
    split = nightly_shards.plan(nightly_shards.groups(links), times, 4)
    assert len(set(split.shard.values())) == 1  # --dist loadfile: a file is one unit
    assert max(split.seconds) == 800.0  # the file's 800 s on one worker, not 800 / 4
