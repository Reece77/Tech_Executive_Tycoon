"""M71r-B sub-task 2 (review 12 item 27; review 11 #20 and #36): `check (timing)` fails, never
skips, without its saves and never times an older commit's save; the shard counts in the Makefile
and the workflows are one number each.

Each guard has a planted failure: a missing save under CI, a prefix restore, a ten-shard matrix
against eleven `check-ci-N` targets (shard 11's tests would never run), a target's `--shard K/N`
naming another count."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

from tests.integration.test_m60_perf import REQUIRE, save_path

ROOT = Path(__file__).resolve().parents[3]
WORKFLOWS = ROOT / ".github" / "workflows"
MAKEFILE = ROOT / "Makefile"


def _wf(name: str) -> dict[str, Any]:
    return yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))


# --- check (timing) --------------------------------------------------------------------------


def test_a_missing_save_fails_under_ci_and_skips_locally(tmp_path: Path) -> None:
    var = "TST_M60_2069_SAVE"
    with pytest.raises(pytest.fail.Exception, match="never times without its saves"):
        save_path(var, {REQUIRE: "1"})
    with pytest.raises(pytest.skip.Exception):
        save_path(var, {})
    with pytest.raises(pytest.fail.Exception, match="not a file"):
        save_path(var, {var: str(tmp_path / "gone.tst.sqlite")})
    real = tmp_path / "m60_2069.tst.sqlite"
    real.write_bytes(b"")
    assert save_path(var, {var: str(real), REQUIRE: "1"}) == real


def _restores(job: dict[str, Any]) -> list[dict[str, Any]]:
    return [s["with"] for s in job["steps"] if str(s.get("uses", "")).startswith("actions/cache")]


def test_the_timing_job_restores_exactly_this_commits_saves_or_fails() -> None:
    jobs = _wf("check.yml")["jobs"]
    timing, build = jobs["timing"], jobs["timing-save"]
    assert timing["needs"] == "timing-save"
    restores = _restores(timing)
    assert len(restores) == 2
    built = {w["key"] for w in _restores(build)}
    for r in restores:
        assert "restore-keys" not in r, "a prefix restore times an older commit's save"
        assert r.get("fail-on-cache-miss") is True
        assert "hashFiles(" in r["key"] and "github.sha" not in r["key"]
        assert r["key"].replace("2069", "N").replace("2100", "N") in {
            k.replace("${{ matrix.save }}", "N") for k in built
        }
    for k in ("backend/tst/**", "backend/data/**", "backend/migrations/**"):
        assert all(k in r["key"] for r in restores), k
    run = next(s for s in timing["steps"] if "make check-timing" in str(s.get("run", "")))
    assert run["env"][REQUIRE] == "1"
    summary = jobs["check"]
    assert set(summary["needs"]) == {"shard", "timing-save", "timing"}
    assert "$SAVES" in summary["steps"][0]["run"]


def test_the_timing_saves_workflow_keys_the_saves_the_same_way() -> None:
    wf = _wf("timing-saves.yml")
    assert list(wf[True]) == ["workflow_dispatch"]  # check.yml builds on a miss
    saved = _restores(wf["jobs"]["build"])[0]["key"]
    assert saved in {w["key"] for w in _restores(_wf("check.yml")["jobs"]["timing-save"])}


# --- shard counts ----------------------------------------------------------------------------


def check_targets(make: str) -> dict[int, str]:
    """check-ci-N -> the `--shard K/M` its recipe passes (the recipe's text)."""
    out: dict[int, str] = {}
    for m in re.finditer(r"^check-ci-(\d+):[^\n]*\n((?:\t[^\n]*\n)+)", make, re.M):
        out[int(m[1])] = m[2]
    return out


def shard_problems(check: dict[str, Any], e2e: dict[str, Any], make: str) -> list[str]:
    problems: list[str] = []
    shards = check["jobs"]["shard"]["strategy"]["matrix"]["shard"]
    n = len(shards)
    if shards != list(range(1, n + 1)):
        problems.append(f"check.yml's matrix is not 1..{n}: {shards}")
    if f"/{n})" not in check["jobs"]["shard"]["name"]:
        problems.append(f"check.yml's job name doesn't say /{n}: {check['jobs']['shard']['name']}")
    targets = check_targets(make)
    if sorted(targets) != list(range(1, n + 1)):
        problems.append(f"the Makefile's check-ci targets {sorted(targets)} against {n} shards")
    for k, recipe in targets.items():
        if f"$(CHECK_CI_TESTS) {k}/{n}" not in recipe:
            problems.append(f"check-ci-{k} doesn't run shard {k}/{n}")
    phony = re.search(r"^\.PHONY:(.*)$", make, re.M)
    listed = set(re.findall(r"check-ci-(\d+)", phony[1] if phony else ""))
    if listed != {str(k) for k in range(1, n + 1)}:
        problems.append(f".PHONY lists check-ci {sorted(listed, key=int)}")
    e2e_shards = e2e["jobs"]["shard"]["strategy"]["matrix"]["shard"]
    m = re.search(r"^E2E_SHARDS \?= (\d+)$", make, re.M)
    if not m or e2e_shards != list(range(1, int(m[1]) + 1)):
        problems.append(f"e2e.yml's matrix {e2e_shards} against E2E_SHARDS {m and m[1]}")
    if f"/{len(e2e_shards)})" not in e2e["jobs"]["shard"]["name"]:
        problems.append(f"e2e.yml's job name doesn't say /{len(e2e_shards)}")
    return problems


def _texts() -> tuple[dict[str, Any], dict[str, Any], str]:
    return _wf("check.yml"), _wf("e2e.yml"), MAKEFILE.read_text(encoding="utf-8")


def test_the_shard_counts_are_tied_to_the_matrices() -> None:
    assert shard_problems(*_texts()) == []


def test_the_nightlys_measuring_shards_match_their_targets() -> None:
    """The nightly measures check and e2e on its own matrices (`durations (check N/M)`)."""
    jobs = _wf("nightly.yml")["jobs"]
    make = MAKEFILE.read_text(encoding="utf-8")
    m = re.search(r"^check-durations-ci:\n\t\$\(CHECK_CI_TESTS\) \$\(SHARD\)/(\d+) ", make, re.M)
    assert m, "check-durations-ci's --shard"
    shards = jobs["check-durations"]["strategy"]["matrix"]["shard"]
    assert shards == list(range(1, int(m[1]) + 1))
    assert f"/{m[1]})" in jobs["check-durations"]["name"]
    e2e = jobs["e2e-durations"]["strategy"]["matrix"]["shard"]
    assert e2e == _wf("e2e.yml")["jobs"]["shard"]["strategy"]["matrix"]["shard"]


@pytest.mark.parametrize(
    "plant",
    ["ten_shards", "target_count", "missing_target", "e2e_count", "job_name"],
)
def test_the_tie_catches_a_planted_mismatch(plant: str) -> None:
    check, e2e, make = _texts()
    shard = check["jobs"]["shard"]
    n = len(shard["strategy"]["matrix"]["shard"])
    if plant == "ten_shards":  # review 12 R12-46: shard 11's tests never run, every guard green
        shard["strategy"]["matrix"]["shard"] = list(range(1, n))
    elif plant == "target_count":
        make = make.replace(f"$(CHECK_CI_TESTS) 4/{n}", f"$(CHECK_CI_TESTS) 4/{n - 1}")
    elif plant == "missing_target":
        make = re.sub(rf"^check-ci-{n}:\n\t[^\n]*\n", "", make, flags=re.M)
    elif plant == "e2e_count":
        e2e["jobs"]["shard"]["strategy"]["matrix"]["shard"] = [1, 2, 3]
    else:
        shard["name"] = shard["name"].replace(f"/{n})", f"/{n + 1})")
    assert shard_problems(check, e2e, make) != []
