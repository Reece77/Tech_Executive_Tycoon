"""Create and edit saves for the M62 Playwright flows (an e2e fixture tool). Never used by the
game.

- `undercut <save dir> <name>`: Rook, a stage-3 company in January 2026 (2010-2025 played by the
  engine, the company doing nothing, so the world and its rivals' strategies are the engine's),
  selling a copy of the largest cost leader's best live product in its core category at 80% of
  its price (docs/formulas.md 67.8 target 2, as tst.balance.m62 sets it up).
- `advance <save dir> <name> <months>`: plays the save's next months with the engine, answering
  open critical events with their first choice.

Usage: uv run --project backend python tools/e2e_m62_save.py <mode> <save dir> <name> [months]
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Final

import e2e_m38_save as m38
from tst.balance import fixtures, m62
from tst.config import Settings
from tst.db.repository import create_save, ledger_balances, open_session
from tst.loader import LoadedData, load_all

SEED: Final = 62
COMPANY: Final = "Rook"
STAGE: Final = 3
YEAR: Final = 2026


def make(save_dir: Path, name: str, data: LoadedData) -> Path:
    path = create_save(
        name, SEED, "funded_spinout", company_name=COMPANY, data=data, save_dir=save_dir
    )
    with open_session(path) as session:
        start = dict(ledger_balances(session))
    m38.SEED, m38.COMPANY, m38.STAGE = SEED, COMPANY, STAGE  # m38's helpers read these
    game = m38._played(data, YEAR)
    m62.place_undercut(game)
    m38._write(path, game.state, game.balances, start)
    fixtures.finish(path, data, team=True, stage=STAGE)
    return path


def main(argv: list[str]) -> int:
    modes = ("undercut", "advance")
    if len(argv) < 4 or argv[1] not in modes or (argv[1] == "advance") != (len(argv) == 5):
        print(__doc__)
        return 2
    data = load_all(Settings().data_dir)
    if argv[1] == "advance":
        m38.advance(Path(argv[2]), argv[3], data, int(argv[4]))
        return 0
    print(make(Path(argv[2]), argv[3], data))
    return 0


if __name__ == "__main__":
    import e2e_cache  # M59: CI keeps the saves it builds (tools/e2e_cache.py)

    sys.exit(e2e_cache.run(__file__, sys.argv[1:], lambda: main(sys.argv)))
