"""Print M50's balance targets (docs/formulas.md 60.3, targets 2-4) on seeds 1-10.

Usage: uv run --project backend python tools/m50_targets.py [--seeds 1-10] [--workers N]
       [--no-strategies] (targets 2-3 only)
"""

from __future__ import annotations

import argparse
import os

from tst.balance import m50
from tst.balance.report import exit_code


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", default="1-10")
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--no-strategies", action="store_true")
    args = parser.parse_args()
    lo, _, hi = args.seeds.partition("-")
    seeds = tuple(range(int(lo), int(hi or lo) + 1))
    text = m50.report(seeds, args.workers, strategies=not args.no_strategies)
    print(text)
    return exit_code(text)  # M71r-B (review 12 R12-48): a MISS row exits 1


if __name__ == "__main__":
    raise SystemExit(main())
