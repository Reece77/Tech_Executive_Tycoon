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
# M71r-B (review 12 R12-35): turns are also named `*_until` (suspended_until, grounded_until,
# curb_until), `*_since` and `deadline*`; `if r.suspended_until` dropped "until Jan 2010" in a
# pre-2010 game
TURN_SUFFIXES = ("_turn", "_until", "_since")


def _turn(node: ast.expr) -> bool:
    name = (
        node.attr
        if isinstance(node, ast.Attribute)
        else node.id
        if isinstance(node, ast.Name)
        else None
    )
    return name is not None and (
        name == "turn" or name.endswith(TURN_SUFFIXES) or name.startswith("deadline")
    )


def _whole(test: ast.expr) -> list[ast.expr]:
    """A truth test's operands: a BoolOp in a test position has every operand tested, its last
    included (`x if a and ref.curb_until else y`; M71r-B, review 12 R12-35)."""
    if isinstance(test, ast.BoolOp):
        return [test, *(e for v in test.values for e in _whole(v))]
    return [test]


def _tested(node: ast.AST) -> list[ast.expr]:
    """The expressions `node` tests for truth."""
    if isinstance(node, ast.If | ast.IfExp | ast.While | ast.Assert):
        return _whole(node.test)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return _whole(node.operand)
    if isinstance(node, ast.BoolOp):
        last = node.values[-1]
        zero = isinstance(last, ast.Constant) and last.value == 0 and len(node.values) == 2
        return [] if zero and isinstance(node.op, ast.Or) else node.values[:-1]
    if isinstance(node, ast.comprehension):
        return [e for test in node.ifs for e in _whole(test)]
    return []


def turn_ors(root: Path = TST) -> list[str]:
    out: list[tuple[Path, int, str]] = []
    for path in sorted(root.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            for test in _tested(node):
                if _turn(test):
                    out.append((path, test.lineno, ast.unparse(node)))
    return [f"{p.relative_to(root)}:{line}: {code}" for p, line, code in sorted(set(out))]


# M71r-B: lines the widened guard found that M71r-B, which edits no game code, hands on. Keyed
# by the line's code (a moved line still matches); a fixed line must leave (the test below).
EDITOR = "format_turn(ym_to_turn(*spec.deadline)) if spec.deadline else None"
CURB = "format_turn(ref.curb_until) if ref.curbed(turn) and ref.curb_until else None"
PAUSED = "p.stage is not None or p.holes_left or p.paused_until"
KNOWN: dict[tuple[str, str], str] = {
    # not a turn: a scenario's deadline is a (year, month) tuple
    ("api/routers/editor.py", EDITOR): "not a turn",
    # handed to M72 (lane B, negative-turn and early-start bugs): a turn 0 read as missing
    ("cli.py", "f' until {r.suspended_until}' if r.suspended_until else ''"): "M72",
    ("cli.py", "f', grounded until {v.grounded_until}' if v.grounded_until else ''"): "M72",
    ("api/refining_views.py", CURB): "M72",
    ("sim/mining/risk.py", "mine.ban_until or until"): "M72",
    ("sim/space/flights.py", "current.grounded_until or turn"): "M72",
    ("sim/automation/chain.py", f"if {PAUSED}:\n    continue"): "M72",
    (
        "balance/strategies_v3.py",
        f"if p.status != 'active' or {PAUSED}:\n    return",
    ): "M72",
}


def _key(line: str) -> tuple[str, str]:
    path, _, code = line.split(":", 2)
    return path, code.strip()


def test_no_optional_turn_is_tested_by_truthiness() -> None:
    assert [x for x in turn_ors() if _key(x) not in KNOWN] == []


def test_every_known_line_is_still_there() -> None:
    found = {_key(x) for x in turn_ors()}
    assert set(KNOWN) <= found, set(KNOWN) - found


def test_the_guard_reads_until_since_and_deadlines(tmp_path: Path) -> None:
    """Review 12 R12-35's three lines, planted, and the last operand of a tested `and`."""
    (tmp_path / "m.py").write_text(
        "def f(r, v, ref, turn, x):\n"
        "    a = f' until {r.suspended_until}' if r.suspended_until else ''\n"
        "    b = 1 if v.grounded_until else 0\n"
        "    c = 1 if ref.curbed(turn) and ref.curb_until else None\n"
        "    d = 1 if x.open_since else 0\n"
        "    e = 1 if x.deadline_turn is not None else 0\n"
        "    g = 1 if not x.deadline else 0\n"
        "    h = 1 if x.until_label else 0\n"
        "    return a, b, c, d, e, g, h\n"
    )
    assert [x.split(":")[1] for x in turn_ors(tmp_path)] == ["2", "3", "4", "5", "7"]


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
