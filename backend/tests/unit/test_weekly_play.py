"""M59b: the weekly's long shards play their runs in parts (tools/weekly_play.py) and judge them
in the shard's own test (TST_V4_LOAD / TST_V5_LOAD): the parts cover the shard's plan once, and
the judge takes exactly the shard's runs, in run_all's order."""

from __future__ import annotations

import importlib.util
from dataclasses import replace
from pathlib import Path

import pytest

from tests.balance import test_v4_balance, test_v5_balance
from tst.balance import v4, v5

SCRIPT = Path(__file__).resolve().parents[3] / "tools" / "weekly_play.py"


def _tool():  # type: ignore[no-untyped-def]
    spec = importlib.util.spec_from_file_location("weekly_play", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("n", [1, 2, 3])
def test_the_parts_cover_the_plan_once(n: int) -> None:
    tool = _tool()
    plan = [(s, seed) for s in v4.PLAYED for seed in tool.seeds("1-10")]
    parts = [tool.part_of(plan, k, n) for k in range(1, n + 1)]
    assert sorted(j for p in parts for j in p) == sorted(plan)
    assert max(map(len, parts)) - min(map(len, parts)) <= 1
    with pytest.raises(ValueError):
        tool.part_of(plan, n + 1, n)


def test_the_v4_judge_takes_exactly_the_shards_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TST_V4_SEEDS", "1-2")
    plan = [(s, seed) for s in v4.PLAYED for seed in (1, 2)]
    runs = [replace(_v4_run(), strategy=s, seed=seed) for s, seed in plan]
    shuffled = runs[1::2] + runs[0::2]  # two parts, as saved
    assert test_v4_balance._loaded(shuffled) == runs
    with pytest.raises(AssertionError):
        test_v4_balance._loaded(shuffled[1:])  # a part's run missing
    with pytest.raises(AssertionError):
        test_v4_balance._loaded([*shuffled, runs[0]])  # a run saved twice


def test_the_v5_judge_takes_exactly_the_shards_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TST_V5_SEEDS", "3-4")
    names = v5.PLAYED
    plan = [(s, seed) for s in names for seed in (3, 4)]
    runs = [v5.V5Run(**{**_v5_fields(), "strategy": s, "seed": seed}) for s, seed in plan]
    assert test_v5_balance._loaded(list(reversed(runs)), names) == runs
    with pytest.raises(AssertionError):
        test_v5_balance._loaded(runs[:-1], names)
    monkeypatch.setenv("TST_V5_SEEDS", "3-5")  # a seed the parts did not play
    with pytest.raises(AssertionError):
        test_v5_balance._loaded(runs, names)


def _v4_run() -> v4.V4Run:
    fields = {f: _blank(t) for f, t in v4.V4Run.__annotations__.items()}
    return v4.V4Run(**fields)


def _v5_fields() -> dict[str, object]:
    return {f: _blank(t) for f, t in v5.V5Run.__annotations__.items()}


def _blank(t: object) -> object:
    text = str(t)
    if text.startswith(("tuple", "Tuple")):
        return ()
    if text.startswith(("dict", "Mapping")):
        return {}
    if "bool" in text:
        return False
    if "float" in text:
        return 0.0
    if "int" in text:
        return 0
    return ""
