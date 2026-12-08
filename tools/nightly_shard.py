"""Run one nightly shard in its two parts (M59b; CI's `make nightly-ci SHARD=K`).

    uv run --project backend python tools/nightly_shard.py K N [--times-out FILE]

The shard's pooled tests run one at a time (`-n 0`: each test's own process pool has the whole
runner), then its single-core tests run in parallel (`-n auto --dist loadfile`);
backend/tests/nightly_shards.py decides which is which. Both parts run whatever the first's
result; the exit code is the worse of the two, a part with no tests counting as a pass. With
--times-out, both parts' measured seconds and CPU seconds are written to FILE (merged by
tools/ci_durations.py into backend/tests/nightly_times.json).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
MARK = "nightly and not weekly"
NO_TESTS = 5  # pytest's exit code when the filter leaves nothing to run
PARTS = {"pooled": ["-n", "0"], "serial": ["-n", "auto", "--dist", "loadfile"]}


def command(k: int, n: int, part: str, times: Path | None) -> list[str]:
    cmd = ["uv", "run", "pytest", "-q", *PARTS[part], "-m", MARK, "-s", "--durations=0"]
    cmd += ["--nightly-shard", f"{k}/{n}", "--nightly-part", part]
    if times is not None:
        cmd += ["--times-out", str(times)]
    return cmd


def worst(codes: list[int]) -> int:
    failed = [c for c in codes if c not in (0, NO_TESTS)]
    return max(failed) if failed else 0


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("k", type=int)
    p.add_argument("n", type=int)
    p.add_argument("--times-out", type=Path)
    a = p.parse_args(argv)
    codes = []
    pieces = []
    for part in PARTS:
        piece = None
        if a.times_out is not None:
            piece = a.times_out.with_name(f"{a.times_out.stem}-{part}.json").resolve()
            pieces.append(piece)
        print(f"== nightly shard {a.k}/{a.n}, {part} part", flush=True)
        codes.append(subprocess.run(command(a.k, a.n, part, piece), cwd=BACKEND).returncode)
    if a.times_out is not None:
        merged: dict[str, object] = {}
        for piece in pieces:
            if piece.exists():
                merged.update(json.loads(piece.read_text()))
                piece.unlink()
        a.times_out.parent.mkdir(parents=True, exist_ok=True)
        a.times_out.write_text(json.dumps(dict(sorted(merged.items())), indent=1) + "\n")
    print(f"== nightly shard {a.k}/{a.n}: exit codes {codes}", flush=True)
    return worst(codes)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
