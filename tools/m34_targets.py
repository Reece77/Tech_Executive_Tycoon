"""Print M34's balance targets (docs/formulas.md 48.5) on seeds 1-10, and target 4 on 1-30.

Usage: uv run --project backend python tools/m34_targets.py [--seeds 1-10]
       [--fine-seeds 1-30] [--workers N]
"""

from __future__ import annotations

import argparse
import os

from tst.balance import m34
from tst.balance.report import exit_code


def _seeds(spec: str) -> range:
    lo, _, hi = spec.partition("-")
    return range(int(lo), int(hi or lo) + 1)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", default="1-10")
    parser.add_argument("--fine-seeds", default="1-30", help="target 4's seeds")
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    args = parser.parse_args()
    results = m34.run(_seeds(args.seeds), args.workers)
    for r in results:
        print(r, flush=True)
    pairs = m34.run_fines(results, _seeds(args.fine_seeds), args.workers)
    for f in pairs:
        print(f)
    text = m34.report(results, pairs)
    print(text)
    return exit_code(text)


if __name__ == "__main__":
    raise SystemExit(main())
