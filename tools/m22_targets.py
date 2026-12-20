"""docs/formulas.md 39.4 targets (M22), printed with their values.

uv run --project backend python tools/m22_targets.py [--seeds 1 2 ... 10] [--jobs N]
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
    from tst.balance import m22
    from tst.balance.report import exit_code

    text = m22.report(m22.run(tuple(args.seeds), args.jobs))
    print(text)
    # M71r-B (review 12 R12-48): targets 1 and 7 are judged (MISSES, NO); 2-6 print
    # readings for tests/balance/test_m22_balance.py to judge
    return 1 if exit_code(text) or "MISSES" in text or text.endswith(": NO") else 0


if __name__ == "__main__":
    raise SystemExit(main())
