from __future__ import annotations

import json
import os
import resource
from collections import defaultdict
from collections.abc import Generator
from pathlib import Path

import pytest

from tests import nightly_shards
from tst.loader import LoadedData, load_all

BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_DIR / "data"
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
DURATIONS_FILE = Path(__file__).resolve().parent / "durations.json"

# Never call the Anthropic API in tests (CLAUDE.md section 8): every event is written by
# MockLLMAdapter, whatever llm_settings.json or a local .env say.
os.environ["TST_LLM_ADAPTER"] = "mock"
# M57r-B (review 10 item 32): conversations' own adapter too, and an empty key that outranks
# any ANTHROPIC_API_KEY in a local .env (pydantic-settings reads the environment first).
os.environ["TST_CONVERSATION_ADAPTER"] = "mock"
os.environ["ANTHROPIC_API_KEY"] = ""
# M57r-B: the test client's host name, beside the loopback names (tst/api/local_guard.py).
os.environ["TST_ALLOWED_HOSTS"] = "testserver"
# Throwaway saves need no fsync (tst/db/session.py; M6 sub-task 0: CI disks are slow to sync).
os.environ.setdefault("TST_SQLITE_SYNC", "OFF")


@pytest.fixture(scope="session")
def loaded() -> LoadedData:
    return load_all(DATA_DIR)


# M56 (SC-3): `--update-golden` and the `golden` fixture are sim-core's guard suite's.
pytest_plugins = ["simcore_testing.plugin"]


def pytest_addoption(parser: pytest.Parser) -> None:
    # --update-golden is sim-core's (simcore_testing.plugin, M56)
    parser.addoption(
        "--update-state-cache",
        action="store_true",
        default=False,
        help="Re-record tests/fixtures/m30_state_hashes.json (M30's state cache; an intentional "
        "result change only, with the reason in CHANGELOG.md)",
    )
    parser.addoption(
        "--shard",
        default=None,
        help="Run one of N shards balanced by measured duration, as K/N (CI's matrix jobs)",
    )
    parser.addoption(
        "--store-durations",
        action="store_true",
        default=False,
        help="Write each test's duration (setup, call and teardown) to tests/durations.json",
    )
    parser.addoption(
        "--durations-out",
        default=None,
        help="Write the durations of the tests this run measured to this JSON file (M59: the "
        "nightly's fresh durations, merged by tools/ci_durations.py)",
    )
    parser.addoption(
        "--nightly-shard",
        default=None,
        help="M59b: run one of the nightly's N shards, as K/N (tests/nightly_shards.py)",
    )
    parser.addoption(
        "--nightly-part",
        choices=("pooled", "serial"),
        default=None,
        help="M59b: with --nightly-shard, only its pooled tests (run with -n 0) or its "
        "single-core tests (-n auto --dist loadfile)",
    )
    parser.addoption(
        "--times-out",
        default=None,
        help="M59b: write each test's seconds and CPU seconds (this process and its reaped "
        "children: a test's process pool) to this JSON file, as tests/nightly_times.json",
    )


# On the 2-core CI runner a test costs about 0.93x its local duration plus 1.2 s (fixtures,
# caches built once per worker, save setup), fitted from two shards with equal local time:
# 176 tests took 467 s and 668 took 761 s. So each test also weighs this much when sharding.
SHARD_OVERHEAD_S = 1.3


# M71r-B (review 12 R12-23): a `check` test that starts its own process pool takes the 2-core
# runner from the shard's other worker, so it costs more than its own duration. M48's guard
# (`m48.run(..., jobs=4)`) left shard 1 a median 7.4 minutes (up to 15) slower than the other
# ten at the same predicted weight over 29 complete CI runs (2026-12-12 to 12-19): about 3.3x
# its 652 s. Such a test weighs POOLED_CHECK x its duration.
POOLED_CHECK: dict[str, float] = {
    "tests/balance/test_m48_balance.py::test_59_4_targets_2_and_3": 3.5,
}


def shard_weight(nodeid: str, durations: dict[str, float], default: float) -> float:
    """A test's weight in the split: its duration (x POOLED_CHECK) plus SHARD_OVERHEAD_S."""
    return durations.get(nodeid, default) * POOLED_CHECK.get(nodeid, 1.0) + SHARD_OVERHEAD_S


def shard_of(nodeids: list[str], durations: dict[str, float], shards: int) -> dict[str, int]:
    """Heaviest first, each to the shard with the least weight so far (ties: the lowest
    shard); a test weighs `shard_weight`. A test missing from the durations file counts as the
    mean of the known ones."""
    known = [durations[n] for n in nodeids if n in durations]
    default = sum(known) / len(known) if known else 1.0
    totals = [0.0] * shards
    shard: dict[str, int] = {}
    for n in sorted(nodeids, key=lambda n: (-shard_weight(n, durations, default), n)):
        k = min(range(shards), key=lambda i: (totals[i], i))
        shard[n] = k
        totals[k] += shard_weight(n, durations, default)
    return shard


# M59b: each `nightly` test's module-scoped fixtures, stashed before -m deselects them, for the
# nightly's groups (tests/nightly_shards.py) and its shard guard (tests/unit/test_ci_shards.py)
NIGHTLY_LINKS = pytest.StashKey[dict[str, list[str]]]()
SHARED_SCOPES = ("class", "module", "package")


def nightly_links(item: pytest.Item) -> list[str] | None:
    """A `nightly` test's class-, module- and package-scoped fixtures (None: not nightly)."""
    if not item.get_closest_marker("nightly") or item.get_closest_marker("weekly"):
        return None
    info = getattr(item, "_fixtureinfo", None)
    defs = info.name2fixturedefs if info is not None else {}
    return sorted(n for n, d in defs.items() if d and d[-1].scope in SHARED_SCOPES)


def pytest_itemcollected(item: pytest.Item) -> None:
    links = nightly_links(item)
    if links is not None:
        item.config.stash.setdefault(NIGHTLY_LINKS, {})[item.nodeid] = links


# The markers CI's `check` leaves out (the Makefile's check-ci-N; `timing` runs alone).
CHECK_SKIPS = ("nightly", "timing", "weekly")
CHECK_TESTS = pytest.StashKey[list[str]]()


@pytest.hookimpl(trylast=True)  # after -m deselection, so `nightly` tests weigh nothing (M7a)
def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    # M59: the tests CI's `check` shards run, as collected here before the shard filter, for
    # the shard guard (tests/unit/test_ci_shards.py)
    config.stash[CHECK_TESTS] = [
        i.nodeid for i in items if not any(i.get_closest_marker(m) for m in CHECK_SKIPS)
    ]
    _nightly_shard(config, items)
    spec = config.getoption("--shard")
    if spec is None:
        return
    k, n = (int(x) for x in spec.split("/"))
    if not 1 <= k <= n:
        raise pytest.UsageError(f"--shard must be K/N with 1 <= K <= N, got {spec}")
    durations = json.loads(DURATIONS_FILE.read_text()) if DURATIONS_FILE.exists() else {}
    shard = shard_of([i.nodeid for i in items], durations, n)
    keep = [i for i in items if shard[i.nodeid] == k - 1]
    config.hook.pytest_deselected(items=[i for i in items if shard[i.nodeid] != k - 1])
    items[:] = keep


def _nightly_shard(config: pytest.Config, items: list[pytest.Item]) -> None:
    """M59b: keep the tests of nightly shard K/N's part (tests/nightly_shards.py)."""
    spec = config.getoption("--nightly-shard")
    if spec is None:
        return
    k, n = (int(x) for x in spec.split("/"))
    if not 1 <= k <= n:
        raise pytest.UsageError(f"--nightly-shard must be K/N with 1 <= K <= N, got {spec}")
    seen = config.stash.get(NIGHTLY_LINKS, {})
    links = {i.nodeid: seen.get(i.nodeid, []) for i in items}
    split = nightly_shards.plan(nightly_shards.groups(links), nightly_shards.load_times(), n)
    part = config.getoption("--nightly-part")

    def kept(i: pytest.Item) -> bool:
        if split.shard[i.nodeid] != k - 1:
            return False
        return part is None or split.pooled[i.nodeid] == (part == "pooled")

    config.hook.pytest_deselected(items=[i for i in items if not kept(i)])
    items[:] = [i for i in items if kept(i)]


_DURATIONS: defaultdict[str, float] = defaultdict(float)
_CPU: defaultdict[str, float] = defaultdict(float)
_CPU_START = pytest.StashKey[float]()


def _cpu_seconds() -> float:
    """This process's CPU seconds and its reaped children's (a test's process pool)."""
    own = resource.getrusage(resource.RUSAGE_SELF)
    kids = resource.getrusage(resource.RUSAGE_CHILDREN)
    return own.ru_utime + own.ru_stime + kids.ru_utime + kids.ru_stime


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item: pytest.Item) -> None:
    item.stash[_CPU_START] = _cpu_seconds()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(
    item: pytest.Item, call: pytest.CallInfo[None]
) -> Generator[None, pytest.TestReport, pytest.TestReport]:
    report = yield
    if call.when == "teardown" and _CPU_START in item.stash:
        report.user_properties.append(("cpu_s", _cpu_seconds() - item.stash[_CPU_START]))
    return report


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    _DURATIONS[report.nodeid] += report.duration
    for name, value in report.user_properties:
        if name == "cpu_s":
            _CPU[report.nodeid] += float(value)


def pytest_sessionfinish(session: pytest.Session) -> None:
    config = session.config
    if hasattr(config, "workerinput"):
        return
    rounded = {n: round(d, 2) for n, d in sorted(_DURATIONS.items())}
    if config.getoption("--store-durations"):
        DURATIONS_FILE.write_text(json.dumps(rounded, indent=1) + "\n")
    out = config.getoption("--durations-out")
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(json.dumps(rounded, indent=1) + "\n")
    times = config.getoption("--times-out")
    if times:
        measured = {
            n: {"s": round(d, 2), "cpu": round(_CPU.get(n, 0.0), 2)}
            for n, d in sorted(_DURATIONS.items())
        }
        Path(times).parent.mkdir(parents=True, exist_ok=True)
        Path(times).write_text(json.dumps(measured, indent=1) + "\n")
