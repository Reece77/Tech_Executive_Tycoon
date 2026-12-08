"""Print M42's balance targets (docs/formulas.md 55.6) on seeds 1-10.

Usage: uv run --project backend python tools/m42_targets.py [--seeds 1-10] [--workers N]
"""

from __future__ import annotations

import argparse
import os

from tst.balance import m42
from tst.balance.report import exit_code


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", default="1-10")
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    args = parser.parse_args()
    lo, _, hi = args.seeds.partition("-")
    seeds = range(int(lo), int(hi or lo) + 1)
    results = m42.run(seeds, args.workers)
    for r in results:
        print(r)
    text = m42.report(results)
    print(text)
    return exit_code(text)


if __name__ == "__main__":
    raise SystemExit(main())
