"""M57r-A sub-task 6 (review 10 item 30): `x_turn or y` treats turn 0 as missing.

In a 2008 game January 2010 (turn 0) is an ordinary month, so an optional turn is tested with
`is not None`, never truthiness. This AST guard fails on any truthiness test of a turn: `turn`
or a `*_turn` name or attribute as an `if`, conditional expression, `while`, `assert`, `not`
operand, comprehension filter or any but the last operand of `and`/`or`. M67r-A (review 11 #29)
widened it from tst/sim and `x or y` to all of tst/ and every truth test. `x_turn or 0` is
allowed: it gives the same value whether the turn is 0 or None."""

from __future__ import annotations

import ast
from pathlib import Path

TST = Path(__file__).resolve().parents[2] / "tst"


def _turn(node: ast.expr) -> bool:
    name = (
        node.attr
        if isinstance(node, ast.Attribute)
        else node.id
        if isinstance(node, ast.Name)
        else None
    )
    return name is not None and (name == "turn" or name.endswith("_turn"))


def _tested(node: ast.AST) -> list[ast.expr]:
    """The expressions `node` tests for truth."""
    if isinstance(node, ast.If | ast.IfExp | ast.While | ast.Assert):
        return [node.test]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return [node.operand]
    if isinstance(node, ast.BoolOp):
        last = node.values[-1]
        zero = isinstance(last, ast.Constant) and last.value == 0 and len(node.values) == 2
        return [] if zero and isinstance(node.op, ast.Or) else node.values[:-1]
    if isinstance(node, ast.comprehension):
        return list(node.ifs)
    return []


def turn_ors(root: Path = TST) -> list[str]:
    out: list[tuple[Path, int, str]] = []
    for path in sorted(root.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            for test in _tested(node):
                if _turn(test):
                    out.append((path, test.lineno, ast.unparse(node)))
    return [f"{p.relative_to(root)}:{line}: {code}" for p, line, code in sorted(set(out))]


def test_no_optional_turn_is_tested_by_truthiness() -> None:
    assert turn_ors() == []


def test_the_guard_catches_one(tmp_path: Path) -> None:
    (tmp_path / "m.py").write_text("def f(p):\n    return p.resolved_turn or p.turn\n")
    assert turn_ors(tmp_path) == ["m.py:2: p.resolved_turn or p.turn"]


def test_the_guard_catches_every_truth_test(tmp_path: Path) -> None:
    (tmp_path / "m.py").write_text(
        "def f(p, state):\n"
        "    a = None if p.failed_turn else 1\n"
        "    if state.turn:\n"
        "        pass\n"
        "    b = not p.closed_turn\n"
        "    c = [x for x in p if x.end_turn]\n"
        "    d = p.ok and state.turn and 1\n"
        "    e = p.closed_turn or 0\n"
        "    f = p.ok and state.turn\n"
        "    return a, b, c, d, e, f\n"
    )
    assert [x.split(":")[1] for x in turn_ors(tmp_path)] == ["2", "3", "5", "6", "7"]
