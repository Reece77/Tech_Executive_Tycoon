"""M57r-B (review 10 item 27): every test file with a `weekly` test is run by a Makefile weekly
target that weekly.yml runs by default, so no weekly guard sits where nothing can fail it (M52's
2100 target did).

M71r-B (review 12 R12-24): a file is weekly when its AST names the marker anywhere (a decorator,
a `pytestmark` of any form: one marker, a list or a tuple, or a `pytest.param(..., marks=...)`).
The line regex missed four list-form files, so dropping test_m30_perf.py (the only guard that
times a January) from both Makefile recipes left this guard green."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
BACKEND = ROOT / "backend"


def marks_weekly(source: str) -> bool:
    """The source names `mark.weekly` anywhere (`pytest.mark.weekly`, `mark.weekly(...)`)."""
    return any(
        isinstance(node, ast.Attribute)
        and node.attr == "weekly"
        and isinstance(node.value, ast.Attribute | ast.Name)
        and (node.value.attr if isinstance(node.value, ast.Attribute) else node.value.id) == "mark"
        for node in ast.walk(ast.parse(source))
    )


def _weekly_files(root: Path = BACKEND) -> set[str]:
    out = set()
    for path in (root / "tests").rglob("test_*.py"):
        if marks_weekly(path.read_text(encoding="utf-8")):
            out.add(path.relative_to(root).as_posix())
    return out


def _targets(text: str | None = None) -> dict[str, str]:
    """weekly-* target -> its recipe."""
    text = (ROOT / "Makefile").read_text(encoding="utf-8") if text is None else text
    out: dict[str, str] = {}
    current: str | None = None
    for line in text.splitlines():
        m = re.match(r"^(weekly-[\w-]+):", line)
        if m:
            current = m[1]
            out[current] = ""
        elif current is not None and line.startswith("\t"):
            out[current] += line + "\n"
        elif line.strip() and not line.startswith("#"):
            current = None
    return out


def _scheduled() -> set[str]:
    """The `weekly` job's default parts and (M59b) the `judge` job's, which run the long v4 and
    M43 shards' targets on their played runs in every scheduled weekly."""
    text = (ROOT / ".github" / "workflows" / "weekly.yml").read_text(encoding="utf-8")
    found = re.search(r"inputs\.parts \|\| '(\[.*?\])'", text)
    assert found, "weekly.yml's default parts list"
    judge = yaml.safe_load(text)["jobs"]["judge"]
    assert "inputs.parts" in judge["if"], "the judge runs on a scheduled (full) weekly"
    pooled = yaml.safe_load(text)["jobs"]["pooled"]  # seeds 1-30 together (Reece, 2026-12-28)
    assert "inputs.parts" in pooled["if"] and "always()" in pooled["if"]
    made = {s["run"].removeprefix("make ") for s in pooled["steps"] if "make " in s.get("run", "")}
    return set(yaml.safe_load(found[1])) | set(judge["strategy"]["matrix"]["part"]) | made


def unscheduled(files: set[str], targets: dict[str, str], scheduled: set[str]) -> list[str]:
    assert set(scheduled) <= set(targets), set(scheduled) - set(targets)
    covered = {
        f
        for name, recipe in targets.items()
        if name in scheduled
        for f in re.findall(r"tests/[\w/]+\.py", recipe)
    }
    return sorted(files - covered)


def test_every_weekly_test_file_runs_in_a_scheduled_weekly_target() -> None:
    missing = unscheduled(_weekly_files(), _targets(), _scheduled())
    assert not missing, f"weekly tests no scheduled weekly target runs: {missing}"


def test_the_list_form_files_are_found() -> None:
    files = _weekly_files()
    for name in ("test_m30_perf", "test_m37_perf", "test_m52_perf", "test_v6_perf"):
        assert any(f.endswith(f"/{name}.py") for f in files), name


def test_the_guard_catches_a_planted_list_form_file(tmp_path: Path) -> None:
    """Review 12 R12-24: a multi-line `pytestmark` list, and dropping test_m30_perf.py from the
    Makefile's recipes, both passed."""
    tests = tmp_path / "tests" / "integration"
    tests.mkdir(parents=True)
    (tests / "test_zz_perf.py").write_text(
        "import pytest\n\npytestmark = [\n    pytest.mark.timing,\n    pytest.mark.weekly,\n]\n",
        encoding="utf-8",
    )
    (tests / "test_zz_param.py").write_text(
        "import pytest\n\nW = [pytest.param(1, marks=pytest.mark.weekly)]\n\n"
        "@pytest.mark.parametrize('x', W)\ndef test_x(x):\n    pass\n",
        encoding="utf-8",
    )
    assert _weekly_files(tmp_path) == {
        "tests/integration/test_zz_perf.py",
        "tests/integration/test_zz_param.py",
    }
    make = (ROOT / "Makefile").read_text(encoding="utf-8")
    assert unscheduled(_weekly_files(), _targets(make), _scheduled()) == []
    dropped = make.replace("tests/integration/test_m30_perf.py", "")
    assert unscheduled(_weekly_files(), _targets(dropped), _scheduled()) == [
        "tests/integration/test_m30_perf.py"
    ]
