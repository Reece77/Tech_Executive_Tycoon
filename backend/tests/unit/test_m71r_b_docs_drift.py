"""M71r-B sub-task 4 (review 12 item 31): docs that drifted from the code, held to it.

CLAUDE.md said four `check` shards while check.yml ran eleven; the CLI's --start-year help and the
API's description left out 1995 after M50c added it."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from tst.api.schemas.saves import CreateSaveIn
from tst.sim.calendar import START_YEARS

ROOT = Path(__file__).resolve().parents[3]
WORDS = {
    "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
}  # fmt: skip


def matrix_size(workflow: str, job: str) -> int:
    data = yaml.safe_load((ROOT / ".github" / "workflows" / workflow).read_text())
    return len(data["jobs"][job]["strategy"]["matrix"]["shard"])


def claude_problems(text: str, check: int, e2e: int) -> list[str]:
    """CLAUDE.md's shard counts (§5's prose and §6's `check (shard N/M)` names) against CI."""
    problems = []
    said = re.search(r"`check` as (\w+) shards", text)
    if said is None or WORDS.get(said.group(1)) != check:
        word = said and said.group(1)
        problems.append(f"§5 says `check` as {word} shards; check.yml runs {check}")
    for m in re.finditer(r"`check \(shard N/(\d+)\)`", text):
        if int(m.group(1)) != check:
            problems.append(f"names check (shard N/{m.group(1)}); check.yml runs {check}")
    for m in re.finditer(r"`e2e \(shard N/(\d+)\)`", text):
        if int(m.group(1)) != e2e:
            problems.append(f"names e2e (shard N/{m.group(1)}); e2e.yml runs {e2e}")
    said = re.search(r"`e2e` as (\w+) shards", text)
    if said is None or WORDS.get(said.group(1)) != e2e:
        problems.append(f"§5 says `e2e` as {said and said.group(1)} shards; e2e.yml runs {e2e}")
    return problems


def test_claude_md_names_cis_shard_counts() -> None:
    text = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    check, e2e = matrix_size("check.yml", "shard"), matrix_size("e2e.yml", "shard")
    assert claude_problems(text, check, e2e) == []
    assert "check (timing)" in text and "timing save" in text


def test_the_shard_count_check_fails_on_a_stale_count() -> None:
    """Planted: the review's text (four shards, N/4) against twelve shards."""
    stale = "`check` as four shards, `e2e` as four shards; twelve `check (shard N/4)` jobs"
    assert claude_problems(stale, 12, 4) == [
        "§5 says `check` as four shards; check.yml runs 12",
        "names check (shard N/4); check.yml runs 12",
    ]
    fresh = "`check` as twelve shards, `e2e` as four shards; `check (shard N/12)`"
    assert claude_problems(fresh, 12, 4) == []


def test_start_year_help_names_every_start_year() -> None:
    from typer.main import get_command

    from tst.cli import app

    command = get_command(app).commands["new-game"]  # type: ignore[attr-defined]
    help_text = next(p.help for p in command.params if p.name == "start_year")
    description = CreateSaveIn.model_fields["start_year"].description or ""
    assert 1995 in START_YEARS
    for year in START_YEARS:
        assert str(year) in help_text, (year, help_text)
        assert str(year) in description, (year, description)
