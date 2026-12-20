"""Each nightly and weekly test's duration on CI, from the last runs (M59b sub-task 1).

    python tools/ci_measure.py [--runs 5] [--top 20] [--out measured.json]

Reads the last RUNS completed runs of `nightly.yml` and `weekly.yml` through the `gh` CLI:

- nightly: every test's duration from the `durations-backend-nightly-*` artifacts (pytest
  `--durations-out`), as the median, minimum and maximum over the runs that measured it, and each
  nightly job's minutes;
- weekly: each job's minutes (a weekly job is one make target, a test or a tool).

Prints markdown tables (the slowest TOP tests and every job) and, with --out, writes the
per-test medians as JSON; with --weekly-out, each weekly job's slowest minutes over the runs read
(backend/tests/weekly_times.json, which the shard guard reads; read only runs since the weekly's
jobs last changed, e.g. `--runs 1` after the change). A cancelled shard's unfinished tests are measured only by the runs
that reached them. A developer tool: it needs `gh` and network access, and is not run by CI.

M71r-B (review 12 R12-23): `--check-out FILE --check-runs N` writes each `check (shard K/M)`
job's minutes in the last N `check` runs whose shards all finished (any branch, push or pull
request), for the current matrix size M (backend/tests/check_shard_minutes.json, which the shard
guard reads beside its prediction).
"""

from __future__ import annotations

import argparse
import io
import json
import re
import statistics
import subprocess
import sys
import zipfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path

REPO = "Reece77/Tech_Executive_Tycoon"


def gh_json(path: str) -> dict:  # type: ignore[type-arg]
    out = subprocess.run(["gh", "api", path], check=True, capture_output=True).stdout
    return json.loads(out)


def gh_bytes(path: str) -> bytes:
    return subprocess.run(["gh", "api", path], check=True, capture_output=True).stdout


def runs(workflow: str, n: int) -> list[dict]:  # type: ignore[type-arg]
    data = gh_json(f"repos/{REPO}/actions/workflows/{workflow}/runs?per_page=50&status=completed")
    out = []
    for r in data["workflow_runs"]:
        if r["conclusion"] in ("success", "failure", "cancelled"):
            jobs = gh_json(f"repos/{REPO}/actions/runs/{r['id']}/jobs?per_page=100")["jobs"]
            if any(_minutes(j) > 5 for j in jobs):  # a skipped scheduled run has no work
                out.append({**r, "jobs": jobs})
        if len(out) == n:
            break
    return out


def _minutes(job: dict) -> float:  # type: ignore[type-arg]
    if not job.get("started_at") or not job.get("completed_at"):
        return 0.0
    a = datetime.fromisoformat(job["started_at"].replace("Z", "+00:00"))
    b = datetime.fromisoformat(job["completed_at"].replace("Z", "+00:00"))
    return (b - a).total_seconds() / 60


def nightly_tests(rs: list[dict]) -> dict[str, list[float]]:  # type: ignore[type-arg]
    seen: dict[str, list[float]] = defaultdict(list)
    for r in rs:
        arts = gh_json(f"repos/{REPO}/actions/runs/{r['id']}/artifacts?per_page=100")["artifacts"]
        for a in arts:
            if not a["name"].startswith("durations-backend-nightly") or a["expired"]:
                continue
            with zipfile.ZipFile(
                io.BytesIO(gh_bytes(f"repos/{REPO}/actions/artifacts/{a['id']}/zip"))
            ) as z:
                for name in z.namelist():
                    for test, s in json.loads(z.read(name)).items():
                        seen[test].append(float(s))
    return seen


def job_table(title: str, rs: list[dict]) -> str:  # type: ignore[type-arg]
    by_job: dict[str, list[tuple[float, str]]] = defaultdict(list)
    for r in rs:
        for j in r["jobs"]:
            if j["started_at"] and j["name"] not in ("changed", "durations"):
                by_job[j["name"]].append((_minutes(j), j["conclusion"] or ""))
    lines = [
        f"### {title}: job minutes, last {len(rs)} runs "
        f"({', '.join(r['head_sha'][:7] for r in rs)})",
        "",
        "| Job | Median | Max | Runs (minutes, conclusion) |",
        "| --- | ---: | ---: | --- |",
    ]
    for name, xs in sorted(by_job.items(), key=lambda kv: -max(m for m, _ in kv[1])):
        ms = [m for m, _ in xs]
        cells = ", ".join(f"{m:.0f}{'' if c == 'success' else ' ' + c}" for m, c in xs)
        lines.append(f"| {name} | {statistics.median(ms):.0f} | {max(ms):.0f} | {cells} |")
    return "\n".join(lines)


def test_table(seen: dict[str, list[float]], top: int) -> str:
    rows = sorted(seen.items(), key=lambda kv: -statistics.median(kv[1]))
    lines = [
        f"### Nightly: the slowest {top} of {len(rows)} tests (seconds, CI)",
        "",
        "| Test | Median | Min | Max | Runs |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for test, xs in rows[:top]:
        med = statistics.median(xs)
        lines.append(f"| `{test}` | {med:.0f} | {min(xs):.0f} | {max(xs):.0f} | {len(xs)} |")
    total = sum(statistics.median(xs) for xs in seen.values())
    lines.append("")
    lines.append(f"Sum of medians: {total:.0f} s ({total / 3600:.1f} test-hours).")
    return "\n".join(lines)


SHARD_JOB = re.compile(r"^check \(shard (\d+)/(\d+)\)$")


def check_shard_runs(n: int, shards: int) -> list[dict]:  # type: ignore[type-arg]
    """The last n `check` runs whose `shards` shard jobs all completed (success or failure: a
    failed test still ran its shard), each shard's job minutes."""
    out: list[dict] = []  # type: ignore[type-arg]
    page = 1
    while len(out) < n and page <= 10:
        data = gh_json(
            f"repos/{REPO}/actions/workflows/check.yml/runs?per_page=50&page={page}&status=completed"
        )
        if not data["workflow_runs"]:
            break
        for r in data["workflow_runs"]:
            jobs = gh_json(f"repos/{REPO}/actions/runs/{r['id']}/jobs?per_page=100")["jobs"]
            minutes: dict[int, float] = {}
            for j in jobs:
                m = SHARD_JOB.match(j["name"])
                if m and int(m[2]) == shards and j["conclusion"] in ("success", "failure"):
                    minutes[int(m[1])] = round(_minutes(j), 1)
            if sorted(minutes) == list(range(1, shards + 1)):
                out.append(
                    {
                        "run": r["id"],
                        "sha": r["head_sha"][:12],
                        "event": r["event"],
                        "minutes": [minutes[k] for k in range(1, shards + 1)],
                    }
                )
            if len(out) == n:
                break
        page += 1
    return out


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--runs", type=int, default=5)
    p.add_argument("--top", type=int, default=20)
    p.add_argument("--out", type=Path)
    p.add_argument("--weekly-out", type=Path)
    p.add_argument("--check-out", type=Path)
    p.add_argument("--check-runs", type=int, default=10)
    a = p.parse_args(argv)
    if a.check_out:
        import yaml

        workflow = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "check.yml"
        shards = len(
            yaml.safe_load(workflow.read_text())["jobs"]["shard"]["strategy"]["matrix"]["shard"]
        )
        found = check_shard_runs(a.check_runs, shards)
        a.check_out.write_text(json.dumps({"shards": shards, "runs": found}, indent=1) + "\n")
        print(f"{a.check_out}: {len(found)} runs of {shards} shards")
        return 0
    nightly = runs("nightly.yml", a.runs)
    weekly = runs("weekly.yml", a.runs)
    seen = nightly_tests(nightly)
    print(test_table(seen, a.top))
    print()
    print(job_table("Nightly", nightly))
    print()
    print(job_table("Weekly", weekly))
    if a.weekly_out:
        slowest: dict[str, float] = {}
        for r in weekly:
            for j in r["jobs"]:
                if j["started_at"]:
                    slowest[j["name"]] = max(slowest.get(j["name"], 0.0), round(_minutes(j), 1))
        a.weekly_out.write_text(json.dumps(dict(sorted(slowest.items())), indent=1) + "\n")
    if a.out:
        a.out.write_text(
            json.dumps(
                {t: round(statistics.median(x), 2) for t, x in sorted(seen.items())}, indent=1
            )
            + "\n"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
