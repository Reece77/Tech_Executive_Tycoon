"""docs/formulas.md 38.5 targets (M21), printed with their values.

uv run --project backend python tools/m21_targets.py [--seeds 1 2 ... 10] [--jobs N]
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent / "backend"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seeds", type=int, nargs="+", default=list(range(1, 11)))
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    args = parser.parse_args()
    os.environ.setdefault("TST_LLM_ADAPTER", "mock")
    os.chdir(BACKEND)
    sys.path.insert(0, str(BACKEND))
    from tst.balance import m21
    from tst.balance.report import exit_code

    text = m21.report(m21.run(tuple(args.seeds), args.jobs))
    print(text)
    return exit_code(text)  # M71r-B (review 12 R12-48): a MISS line exits 1


if __name__ == "__main__":
    raise SystemExit(main())
