"""M71r-B sub-task 1 (review 12 item 26, ruling 9; review 11 #21 and ruling 5): a skipped nightly,
a re-run or a pull request's run can't read green.

tools/ci_gate.py judges plain dicts shaped as GitHub's API returns them; each test plants one
failure the review found (m67r-b-done tagged off attempt 2; four skipped nightlies concluding
success; v7.1.0's release gate taking any attempt and no `compare`)."""

from __future__ import annotations

import importlib.util
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
WORKFLOWS = ROOT / ".github" / "workflows"
REPO = "Reece77/Tech_Executive_Tycoon"
SHA = "a" * 40


def _gate() -> ModuleType:
    spec = importlib.util.spec_from_file_location("ci_gate", ROOT / "tools" / "ci_gate.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gate = _gate()


def run(rid: int, **over: Any) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": rid,
        "head_sha": SHA,
        "event": "push",
        "head_branch": "main",
        "head_repository": {"full_name": REPO},
        "run_attempt": 1,
        "status": "completed",
        "conclusion": "success",
        "created_at": f"2026-12-{rid:02d}T03:17:00Z",
    }
    return out | over


def green() -> dict[str, list[dict[str, Any]]]:
    return {"check.yml": [run(1)], "e2e.yml": [run(2)], "determinism.yml": [run(3)]}


JOBS = {1: "check", 2: "e2e", 3: "compare"}


def jobs(conclusion: str = "success", missing: int = 0) -> Any:
    def read(rid: int) -> Sequence[dict[str, Any]]:
        if rid == missing:
            return [{"name": "digests (ubuntu-latest)", "conclusion": "success"}]
        return [{"name": JOBS.get(rid, "other"), "conclusion": conclusion}]

    return read


def test_first_attempt_pushes_that_all_succeeded_pass() -> None:
    assert gate.judge_commit(SHA, REPO, green(), jobs()) == (gate.PASS, [])


@pytest.mark.parametrize(
    ("workflow", "plant", "says"),
    [
        ("check.yml", {"run_attempt": 2}, "attempt 2"),  # m67r-b-done, run 48088046635
        ("e2e.yml", {"conclusion": "failure"}, "concluded failure"),
        ("determinism.yml", {"event": "pull_request"}, "only pull_request"),
        ("check.yml", {"head_repository": {"full_name": "someone/fork"}}, "no run from a push"),
        ("e2e.yml", {"head_branch": "m71r-b"}, "no run from a push"),
        ("check.yml", {"head_sha": "b" * 40}, "no run from a push"),
    ],
)
def test_a_rerun_a_failure_or_another_events_run_fails(
    workflow: str, plant: dict[str, Any], says: str
) -> None:
    runs = green()
    runs[workflow] = [runs[workflow][0] | plant]
    status, problems = gate.judge_commit(SHA, REPO, runs, jobs())
    assert status == gate.FAIL
    assert any(says in p and p.startswith(workflow) for p in problems), problems


def test_a_rerun_beside_a_first_attempt_still_fails() -> None:
    runs = green()
    runs["check.yml"].append(run(4, run_attempt=3))
    assert gate.judge_commit(SHA, REPO, runs, jobs())[0] == gate.FAIL


def test_the_compare_job_is_required() -> None:
    """v7.1.0's gate read `check` and `e2e` only (R12-50)."""
    status, problems = gate.judge_commit(SHA, REPO, green(), jobs(missing=3))
    assert status == gate.FAIL and "job `compare` in run 3 is missing" in problems[0]
    status, _ = gate.judge_commit(SHA, REPO, green(), jobs(conclusion="skipped"))
    assert status == gate.FAIL


def test_a_run_still_going_is_pending_and_a_failure_beats_it() -> None:
    runs = green()
    runs["e2e.yml"] = [run(2, status="in_progress", conclusion=None)]
    assert gate.judge_commit(SHA, REPO, runs, jobs())[0] == gate.PENDING
    runs["check.yml"] = [run(1, conclusion="failure")]
    assert gate.judge_commit(SHA, REPO, runs, jobs())[0] == gate.FAIL


# --- the nightly ---------------------------------------------------------------------------


def nightly_jobs(skipped: set[int]) -> Any:
    def read(rid: int) -> Sequence[dict[str, Any]]:
        c = "skipped" if rid in skipped else "success"
        return [
            {"name": "changed", "conclusion": "success"},
            {"name": gate.NIGHTLY_PROBE, "conclusion": c},
        ]

    return read


def test_a_skipped_nightly_is_not_the_last_real_one() -> None:
    """Review 12 R12-20: 12-14 ran (failed); 12-15 to 12-18 skipped everything. The last real
    nightly is 12-14's, whatever the skipped runs concluded."""
    runs = [run(14, conclusion="failure")] + [run(d, head_sha="c" * 40) for d in range(15, 19)]
    last = gate.last_real_nightly(runs, nightly_jobs(skipped={15, 16, 17, 18}), current_id=19)
    assert last is not None and last["id"] == 14


def test_a_cancelled_or_neutral_run_and_this_run_are_skipped() -> None:
    runs = [run(10), run(11, conclusion="cancelled"), run(12, head_branch="m71r-b"), run(13)]
    assert gate.last_real_nightly(runs, nightly_jobs(set()), current_id=13)["id"] == 10  # type: ignore[index]
    assert gate.last_real_nightly([], nightly_jobs(set()), current_id=1) is None


def test_the_nightly_runs_whenever_main_moved_however_late_the_cron() -> None:
    """The 25-hour window missed a commit landing early in a 27.8-hour gap; a commit compare
    can't. Same commit: skip, naming the last verdict."""
    last = run(14, conclusion="failure", html_url="https://example/14")
    assert gate.nightly_decision("d" * 40, "schedule", last) == {"run": "true"}
    assert gate.nightly_decision(SHA, "workflow_dispatch", last) == {"run": "true"}
    assert gate.nightly_decision(SHA, "schedule", None) == {"run": "true"}
    skip = gate.nightly_decision(SHA, "schedule", last)
    assert skip["run"] == "false" and skip["last_conclusion"] == "failure"
    assert skip["last_id"] == "14"


# --- the workflows use it -----------------------------------------------------------------


def _wf(name: str) -> dict[str, Any]:
    return yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))


def test_tag_milestone_takes_only_a_first_attempt_push_to_this_repository() -> None:
    wf = _wf("tag-milestone.yml")
    on = wf[True]["workflow_run"]  # PyYAML reads the bare key `on` as True
    assert sorted(on["workflows"]) == ["check", "determinism", "e2e"]
    cond = " ".join(wf["jobs"]["tag"]["if"].split())
    for part in (
        "github.event.workflow_run.conclusion == 'success'",
        "github.event.workflow_run.event == 'push'",
        "github.event.workflow_run.run_attempt == 1",
        "github.event.workflow_run.head_repository.full_name == github.repository",
        "github.event.workflow_run.head_branch == 'main'",
    ):
        assert part in cond, part
    script = wf["jobs"]["tag"]["steps"][-1]["run"]
    assert 'tools/ci_gate.py commit "$SHA" --pending-ok' in script
    assert script.index("ci_gate.py") < script.index("git tag -a")


def test_the_release_gate_uses_the_same_check() -> None:
    script = "\n".join(s.get("run", "") for s in _wf("release.yml")["jobs"]["gate"]["steps"])
    assert 'tools/ci_gate.py commit "$SHA"' in script
    assert "check_name" not in script  # the old read: the latest check run, any attempt


def test_a_skipped_nightly_ends_neutral_never_success() -> None:
    jobs_ = _wf("nightly.yml")["jobs"]
    assert "ci_gate.py nightly" in jobs_["changed"]["steps"][-1]["run"]
    assert "since=" not in jobs_["changed"]["steps"][-1]["run"]  # no time window
    neutral = jobs_["neutral"]
    assert neutral["if"] == "needs.changed.outputs.run == 'false'"
    body = neutral["steps"][-1]["run"]
    assert "gh run cancel" in body and body.rstrip().endswith("exit 1")
    for name, job in jobs_.items():
        if name not in ("changed", "neutral", "durations"):
            assert job["if"] == "needs.changed.outputs.run == 'true'", name
    assert jobs_["durations"]["if"] == "always() && needs.changed.outputs.run == 'true'"
