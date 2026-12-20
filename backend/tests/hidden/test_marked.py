"""Review 12 ruling 2 (B04, A05): a dataclass field whose comment says it is hidden is marked
with `field(metadata=HIDDEN)`, so the harness's arms and every view guard see it. A comment
that names hidden values without the field being one is listed with why."""

from __future__ import annotations

import ast
import re
from pathlib import Path

SIM = Path(__file__).resolve().parents[2] / "tst" / "sim"
SAYS_HIDDEN = re.compile(
    r"never shown|not shown|hidden until|hidden from|never revealed|true value|\(hidden\)|"
    r"engine only|never sent",
    re.IGNORECASE,
)
# Fields whose comment speaks of hidden values without the field being one.
NOT_HIDDEN: dict[str, str] = {}


def _is_dataclass(node: ast.ClassDef) -> bool:
    for d in node.decorator_list:
        target = d.func if isinstance(d, ast.Call) else d
        if isinstance(target, ast.Name) and target.id == "dataclass":
            return True
    return False


def _unmarked() -> list[str]:
    out: list[str] = []
    for path in sorted(SIM.rglob("*.py")):
        lines = path.read_text().splitlines()
        for node in ast.walk(ast.parse("\n".join(lines))):
            if not isinstance(node, ast.ClassDef) or not _is_dataclass(node):
                continue
            for st in node.body:
                if not isinstance(st, ast.AnnAssign) or not isinstance(st.target, ast.Name):
                    continue
                text = "\n".join(lines[st.lineno - 1 : st.end_lineno])
                above = lines[st.lineno - 2].strip() if st.lineno >= 2 else ""
                comment = text.split("#", 1)[1] if "#" in text else ""
                if above.startswith("#"):
                    comment += " " + above
                if SAYS_HIDDEN.search(comment) and "HIDDEN" not in text:
                    out.append(f"{path.relative_to(SIM)} {node.name}.{st.target.id}")
    return out


def test_fields_said_to_be_hidden_are_marked() -> None:
    unmarked = set(_unmarked())
    assert unmarked - set(NOT_HIDDEN) == set(), "mark these with field(metadata=HIDDEN)"
    assert set(NOT_HIDDEN) <= unmarked, "a NOT_HIDDEN entry no longer needs listing"


def test_the_guard_finds_an_unmarked_field(tmp_path: Path, monkeypatch: object) -> None:
    """A planted unmarked field described as hidden fails the guard."""
    import tests.hidden.test_marked as me

    (tmp_path / "x.py").write_text(
        "from dataclasses import dataclass\n\n\n@dataclass\nclass X:\n"
        "    grade: float  # the true value, never shown\n"
    )
    old = me.SIM
    me.SIM = tmp_path
    try:
        assert _unmarked() == ["x.py X.grade"]
    finally:
        me.SIM = old
