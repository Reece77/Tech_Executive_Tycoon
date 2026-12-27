"""M67r-B sub-task 7 (review 11 item 23): the target tools' exit codes and the known misses'
messages."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from tst.balance.known_misses import Reading, known_text
from tst.balance.report import Row, exit_code, table

TOOLS = Path(__file__).resolve().parents[3] / "tools"
GUARDED = ("m31", "m33", "m34", "m38", "m39", "m40", "m41", "m42", "m43a", "m44", "m62")


def test_a_miss_exits_1_and_a_known_miss_or_a_met_target_0() -> None:
    met = Row("2", "x", "1", ">= 1", True)
    missed = Row("2", "x", "0", ">= 1", False)
    assert exit_code(table([met])) == 0
    assert exit_code(table([met, missed])) == 1
    assert exit_code(table([Row("I1", "gap", "-0.5", "+3 to +10", False, score=0.005)])) == 0
    assert exit_code("M62.T2           MISS  a price war on 3 of 10 seeds") == 1
    assert exit_code("gross margin (>= 4): MISSED") == 1
    assert exit_code("| 2039 | 12% | pass |") == 0
    assert exit_code("| 2039 | 12% | MISS |") == 1
    assert exit_code("M62.T2           met   a price war on 8 of 10 seeds") == 0


@pytest.mark.parametrize("name", GUARDED)
def test_each_target_tool_returns_its_exit_code(name: str) -> None:
    """Each tool's main returns exit_code(report) and the module exits with it."""
    source = (TOOLS / f"{name}_targets.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    assert ast.unparse(main.returns) == "int"  # type: ignore[arg-type]
    assert "return exit_code(text)" in ast.unparse(main)
    assert "raise SystemExit(main())" in source


def test_the_xfail_message_carries_each_reading() -> None:
    # M68: I1 in place of V4.T4, closed (+68 months)
    text = known_text([Reading("I1", False, 0.005), Reading("M50.T2.failures", False, 1.5)])
    assert "I1 score 0.005 (bound 0.01)" in text and "M50.T2.failures score 1.500" in text
    assert known_text([Reading("I1", True, -0.04)]) == ""
