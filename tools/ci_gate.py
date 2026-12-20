"""CI verdicts that green must not fake (M71r-B, review 12 item 26, rulings 9 and review 11's 5).

    python tools/ci_gate.py commit SHA [--repo OWNER/NAME] [--pending-ok]
    python tools/ci_gate.py nightly SHA --run-id ID [--repo OWNER/NAME]

`commit` (tag-milestone and release): SHA passes only when each workflow in REQUIRED has a run
for it that came from a push to this repository's `main` (not a pull request, not a fork), is
on its first attempt (a re-run's `run_attempt` is 2 or more: ruling 5 forbids re-running a
failed check to green), completed with success, and whose named job succeeded (the summary jobs
`check` and `e2e`, and determinism's `compare`). Exit 0 passes, 1 fails naming each problem, 2
means a run is still going (with `--pending-ok` that is not an error: tag-milestone runs again
when the last of the three finishes).

`nightly` (nightly.yml's `changed` job): a scheduled nightly runs unless `main`'s head is the
head commit of the last nightly on `main` that ran (its `nightly (balance)` job was not skipped)
and judged (success or failure). It prints `run=true|false` and, when skipping, `last_*` lines
for the job summary: the skipped run then ends neutral, never success (review 11 #21). The 25-hour
window it replaces missed commits whenever GitHub started the cron late (up to 31.7 hours apart).

Standard library only, and `gh api` for the reads; the judging functions take plain dicts, so
`backend/tests/unit/test_m71r_b_ci_gate.py` plants each failure.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from typing import Any

Run = Mapping[str, Any]
Job = Mapping[str, Any]

# workflow file -> the job whose success it must show
REQUIRED: dict[str, str] = {"check.yml": "check", "e2e.yml": "e2e", "determinism.yml": "compare"}
NIGHTLY = "nightly.yml"
NIGHTLY_PROBE = "nightly (balance)"  # skipped in a run that skipped everything
PASS, FAIL, PENDING = 0, 1, 2


def _own_push(run: Run, repo: str) -> bool:
    head = run.get("head_repository") or {}
    return (
        run.get("event") == "push"
        and run.get("head_branch") == "main"
        and head.get("full_name") == repo
    )


def judge_commit(
    sha: str,
    repo: str,
    runs: Mapping[str, Sequence[Run]],
    jobs: Callable[[int], Sequence[Job]],
) -> tuple[int, list[str]]:
    """(PASS | FAIL | PENDING, problems) for SHA. `runs` maps each REQUIRED workflow file to
    its runs (any SHA, any event); `jobs(run_id)` lists a run's jobs (latest attempt)."""
    problems: list[str] = []
    pending: list[str] = []
    for workflow, job_name in REQUIRED.items():
        mine = [r for r in runs.get(workflow, ()) if r.get("head_sha") == sha]
        pushes = [r for r in mine if _own_push(r, repo)]
        if not pushes:
            others = sorted({str(r.get("event")) for r in mine})
            problems.append(
                f"{workflow}: no run from a push to {repo}'s main on {sha[:12]}"
                + (f" (only {', '.join(others)})" if others else "")
            )
            continue
        for r in pushes:
            rid = r.get("id")
            attempt = int(r.get("run_attempt") or 1)
            if attempt != 1:
                problems.append(
                    f"{workflow}: run {rid} is attempt {attempt}; only a first attempt counts "
                    "(ruling 5: a failed check is never re-run to green)"
                )
                continue
            if r.get("status") != "completed":
                pending.append(f"{workflow}: run {rid} is {r.get('status')}")
                continue
            if r.get("conclusion") != "success":
                problems.append(f"{workflow}: run {rid} concluded {r.get('conclusion')}")
                continue
            named = [j for j in jobs(int(rid)) if j.get("name") == job_name]
            if not named or any(j.get("conclusion") != "success" for j in named):
                state = ", ".join(str(j.get("conclusion")) for j in named) or "missing"
                problems.append(f"{workflow}: job `{job_name}` in run {rid} is {state}")
    if problems:
        return FAIL, problems
    if pending:
        return PENDING, pending
    return PASS, []


def last_real_nightly(
    runs: Sequence[Run], jobs: Callable[[int], Sequence[Job]], current_id: int
) -> Run | None:
    """The newest nightly on `main`, other than this one, that ran its jobs and judged."""
    for r in sorted(runs, key=lambda r: str(r.get("created_at")), reverse=True):
        if int(r.get("id") or 0) == current_id or r.get("head_branch") != "main":
            continue
        if r.get("status") != "completed" or r.get("conclusion") not in ("success", "failure"):
            continue  # a neutral (cancelled) skip, a cancel or a run still going judged nothing
        probe = [j for j in jobs(int(r["id"])) if j.get("name") == NIGHTLY_PROBE]
        if probe and all(j.get("conclusion") != "skipped" for j in probe):
            return r
    return None


def nightly_decision(sha: str, event: str, last: Run | None) -> dict[str, str]:
    """`run` = 'true' unless a scheduled run would repeat the last real nightly's commit."""
    if event != "schedule" or last is None or last.get("head_sha") != sha:
        return {"run": "true"}
    return {
        "run": "false",
        "last_id": str(last.get("id")),
        "last_url": str(last.get("html_url", "")),
        "last_conclusion": str(last.get("conclusion")),
        "last_sha": str(last.get("head_sha")),
    }


# --- the reads (gh api) --------------------------------------------------------------------


def _gh(path: str) -> Any:
    out = subprocess.run(["gh", "api", path], check=True, capture_output=True, text=True)
    return json.loads(out.stdout)


def _runs(repo: str, workflow: str, query: str) -> list[Run]:
    data = _gh(f"repos/{repo}/actions/workflows/{workflow}/runs?{query}&per_page=100")
    return list(data.get("workflow_runs", []))


def _jobs(repo: str) -> Callable[[int], Sequence[Job]]:
    def read(run_id: int) -> Sequence[Job]:
        return list(_gh(f"repos/{repo}/actions/runs/{run_id}/jobs?per_page=100").get("jobs", []))

    return read


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("mode", choices=("commit", "nightly"))
    parser.add_argument("sha")
    parser.add_argument("--repo", default=None, help="OWNER/NAME (default: $GITHUB_REPOSITORY)")
    parser.add_argument("--pending-ok", action="store_true")
    parser.add_argument("--run-id", type=int, default=0)
    parser.add_argument("--event", default="schedule")
    args = parser.parse_args(argv)
    repo = args.repo or os.environ["GITHUB_REPOSITORY"]
    if args.mode == "commit":
        runs = {w: _runs(repo, w, f"head_sha={args.sha}") for w in REQUIRED}
        status, lines = judge_commit(args.sha, repo, runs, _jobs(repo))
        for line in lines:
            print(("::error::" if status == FAIL else "") + line)
        if status == PASS:
            print(f"{args.sha[:12]}: " + ", ".join(REQUIRED.values()) + " succeeded on attempt 1")
        if status == PENDING and args.pending_ok:
            print("still running: the last workflow to finish runs this gate again")
        return status
    runs = _runs(repo, NIGHTLY, "branch=main&status=completed")
    decision = nightly_decision(
        args.sha, args.event, last_real_nightly(runs, _jobs(repo), args.run_id)
    )
    for k, v in decision.items():
        print(f"{k}={v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
