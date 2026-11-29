"""M56: the personal-book half of the recorded form, played (docs/tasks/M56-shared-core.md
decision 8). M30's runs and the PM ruling's three saves hold no personal-book entry, so this
credits a founder's personal book as M26's scripts do (tst.balance.m26._cash) and prints M30's
digest after each of `--months` months of the research_heavy script. Run it on `main` and on
the branch: the lines must be identical.

    uv run --project backend python tools/m56_personal_proof.py [--seed 1] [--months 12]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent / "backend"


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--months", type=int, default=12)
    args = p.parse_args()
    sys.path.insert(0, str(BACKEND))
    from tst.balance import m26, m30
    from tst.balance.game import start_game
    from tst.balance.report import SCENARIO

    game = start_game(m30.loaded(), args.seed, SCENARIO)
    m26._cash(game)
    script, digester = m30.strategy("research_heavy"), m30.Digester()
    for _ in range(args.months):
        script(game)
        game.turn()
        lines = sum(len(e.lines) for e in game.state.personal_book)
        print(f"turn {game.state.turn} personal lines {lines}: {m30.month_digest(digester, game)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
