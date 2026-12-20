"""M53's balance targets (docs/formulas.md 62.5): tst.balance.m53, printed.

uv run --project backend python tools/m53_targets.py [--seeds 1-10] [--workers 4]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from tst.balance import m53  # noqa: E402
from tst.balance.report import exit_code  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", default="1-10")
    p.add_argument("--workers", type=int, default=4)
    a = p.parse_args()
    lo, _, hi = a.seeds.partition("-")
    seeds = range(int(lo), int(hi or lo) + 1)
    text = m53.report(m53.run(tuple(seeds), a.workers))
    print(text)
    return exit_code(text)  # M71r-B (review 12 R12-48): a MISSED target exits 1


if __name__ == "__main__":
    raise SystemExit(main())
