"""M62's balance targets (docs/formulas.md 67.8): tst.balance.m62, printed.

uv run --project backend python tools/m62_targets.py [--seeds 1-10] [--workers 4]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from tst.balance import m62
from tst.balance.report import exit_code


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", default="1-10")
    p.add_argument("--workers", type=int, default=4)
    a = p.parse_args()
    lo, _, hi = a.seeds.partition("-")
    results = m62.run(tuple(range(int(lo), int(hi or lo) + 1)), a.workers)
    for r in results:
        print(
            f"seed {r.seed}: war={r.war} ({r.war_target}) bid={r.bid_score:.1f} "
            f"guess {r.right_average}/{r.right_weak} of {r.guesses} switches={r.switches} "
            f"pairs={len(r.price_gaps)}",
            flush=True,
        )
    text = "\n".join(str(t) for t in m62.targets(results))
    print(text)
    return exit_code(text)


if __name__ == "__main__":
    raise SystemExit(main())
