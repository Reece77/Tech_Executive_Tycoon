"""M71r-B sub-task 3 (review 12 item 28, R12-48): every target tool's exit code.

M67r-B guarded eleven tools by name; the rest printed MISS and exited 0. This guard reads every
`tools/*_targets.py`: its `__main__` exits with main's result, and main's result is judged (not
a constant) unless the tool only prints readings, in which case the report it prints carries no
verdict word. A tool that starts printing verdicts therefore has to start exiting on them."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
TOOLS = ROOT / "tools"
BALANCE = ROOT / "backend" / "tst" / "balance"

# Tools whose reports print readings and bands but judge nothing: the nightly's
# tests/balance/test_mX_*.py judge them. Each is checked to print no verdict word.
READINGS_ONLY = frozenset(
    {
        "m10b", "m10c", "m11", "m12a", "m12b", "m13", "m13b", "m14", "m14b", "m16", "m17",
        "m19", "m24", "m27", "m27b", "m28",
    }
)  # fmt: skip

VERDICT = re.compile(r"\b(PASS|MISS|MISSED|MISSES|FAIL|FAILED)\b")
VERDICT_MARKS = frozenset({"met", "ok", "pass", "yes", "no", "NO", "holds"})


def _main(tree: ast.Module) -> ast.FunctionDef | None:
    return next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main"), None)


def _is_main_call(node: ast.expr | None) -> bool:
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "main"


def _exit_value(node: ast.AST) -> ast.expr | None:
    """What `raise SystemExit(x)` or `sys.exit(x)` exits with (None for anything else)."""
    if isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call):
        call = node.exc
        if ast.unparse(call.func) == "SystemExit" and call.args:
            return call.args[0]
    is_exit = isinstance(node, ast.Call) and ast.unparse(node.func) == "sys.exit"
    if is_exit and isinstance(node, ast.Call) and node.args:
        return node.args[0]
    return None


def _exits_with_main(tree: ast.Module) -> bool:
    """`raise SystemExit(main())` or `sys.exit(main())` under `if __name__ == "__main__"`."""
    blocks = [n for n in tree.body if isinstance(n, ast.If) and "__main__" in ast.unparse(n.test)]
    return any(_is_main_call(_exit_value(sub)) for b in blocks for sub in ast.walk(b))


def _judged(main: ast.FunctionDef) -> bool:
    """main returns, or raises SystemExit with, something other than a constant."""
    for sub in ast.walk(main):
        value = sub.value if isinstance(sub, ast.Return) else _exit_value(sub)
        if value is not None and not isinstance(value, ast.Constant):
            return True
    return False


def _balance_modules(tree: ast.Module) -> list[str]:
    names = []
    for sub in ast.walk(tree):
        if isinstance(sub, ast.ImportFrom) and sub.module == "tst.balance":
            names += [a.name for a in sub.names]
    return names


def verdict_words(source: str) -> list[tuple[int, str]]:
    """String literals in a report module that read as a verdict."""
    found = []
    for sub in ast.walk(ast.parse(source)):
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
            text = sub.value
            if VERDICT.search(text) or text.strip() in VERDICT_MARKS:
                found.append((sub.lineno, text.strip()))
    return sorted(found)


def tool_problems(
    name: str, source: str, readings_only: frozenset[str], balance: Path = BALANCE
) -> list[str]:
    tree = ast.parse(source)
    main = _main(tree)
    if main is None:
        return [f"{name}: no main()"]
    problems = []
    if not _exits_with_main(tree):
        problems.append(f"{name}: __main__ does not exit with main()'s result")
    if name in readings_only:
        for module in _balance_modules(tree):
            path = balance / f"{module}.py"
            if path.exists():
                words = verdict_words(path.read_text(encoding="utf-8"))
                if words:
                    problems.append(
                        f"{name}: prints verdicts ({module}.py {words[:3]}) but is listed as "
                        "readings only: exit on them"
                    )
    elif not _judged(main):
        problems.append(f"{name}: main() exits with a constant whatever the report reads")
    return problems


def _tools() -> list[str]:
    return sorted(p.name.removesuffix("_targets.py") for p in TOOLS.glob("*_targets.py"))


def test_there_are_target_tools_to_guard() -> None:
    assert len(_tools()) >= 50
    assert set(_tools()) >= READINGS_ONLY


@pytest.mark.parametrize("name", _tools())
def test_every_target_tool_exits_on_what_it_reads(name: str) -> None:
    source = (TOOLS / f"{name}_targets.py").read_text(encoding="utf-8")
    assert tool_problems(name, source, READINGS_ONLY) == []


def test_the_guard_catches_a_tool_that_prints_a_miss_and_exits_0(tmp_path: Path) -> None:
    """Planted: the shapes review 12 found (m36, m37, m50, m53-m55 before this milestone)."""
    (tmp_path / "judge.py").write_text(
        'def report(x):\n    return "MISS" if x else "pass"\n', encoding="utf-8"
    )
    (tmp_path / "plain.py").write_text(
        'def report(x):\n    return f"reading {x} (band 1-2)"\n', encoding="utf-8"
    )
    prints_and_exits_0 = (
        "from tst.balance import judge\n\ndef main() -> int:\n"
        "    print(judge.report(1))\n    return 0\n\n"
        'if __name__ == "__main__":\n    raise SystemExit(main())\n'
    )
    never_exits = (
        "from tst.balance import judge\nfrom tst.balance.report import exit_code\n\n"
        "def main() -> int:\n    text = judge.report(1)\n    print(text)\n"
        '    return exit_code(text)\n\nif __name__ == "__main__":\n    main()\n'
    )
    exits_0_in_main = (
        "from tst.balance import judge\n\ndef main() -> None:\n"
        "    print(judge.report(1))\n    raise SystemExit(0)\n\n"
        'if __name__ == "__main__":\n    raise SystemExit(main())\n'
    )
    readings = prints_and_exits_0.replace("judge", "plain")
    judged = never_exits.replace("    main()\n", "    raise SystemExit(main())\n")
    none = frozenset({"r"})
    assert tool_problems("a", prints_and_exits_0, none, tmp_path) == [
        "a: main() exits with a constant whatever the report reads"
    ]
    assert tool_problems("b", never_exits, none, tmp_path) == [
        "b: __main__ does not exit with main()'s result"
    ]
    assert tool_problems("c", exits_0_in_main, none, tmp_path) == [
        "c: main() exits with a constant whatever the report reads"
    ]
    # Listed as readings only, but its report judges: the guard says exit on it.
    assert tool_problems("r", prints_and_exits_0, none, tmp_path)[0].startswith(
        "r: prints verdicts (judge.py [(2, 'MISS'), (2, 'pass')]"
    )
    assert tool_problems("r", readings, none, tmp_path) == []
    assert tool_problems("d", judged, none, tmp_path) == []


def test_the_newly_judged_tools_exit_1_on_a_miss() -> None:
    """The five review 12 named and the older judged ones now return a judged code."""
    judged = ("m18", "m20", "m21", "m22", "m26", "m36", "m37", "m47", "m50", "m53", "m54", "m55")
    for name in judged:
        source = (TOOLS / f"{name}_targets.py").read_text(encoding="utf-8")
        main = _main(ast.parse(source))
        assert main is not None and _judged(main), name
        assert name not in READINGS_ONLY


def test_m54s_met_column_no_exits_1() -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location("m54_targets", TOOLS / "m54_targets.py")
    assert spec is not None and spec.loader is not None
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    assert tool.missed("| 2 NIM | 1%-3% | 2% | yes |") == 0
    assert tool.missed("| 2 NIM | 1%-3% | 2% | yes |\n| 3 runs | >= 7 | 4 | no |") == 1
