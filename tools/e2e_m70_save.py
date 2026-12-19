"""Create the save for the M70 Playwright flows and the practice save (an e2e fixture tool).
Never used by the game.

- `talent <save dir> <name>` (the practice save `pt-talent`): Scout & Co, a stage-3 company in
  April 2012 (2010 to March 2012 played by the engine, the player's company doing nothing, so the
  world and its rivals are the engine's): $1B of extra funding, a core team (fixtures.add_team),
  a mid engineer and an unassigned senior talent scout with a good eye (judgement 16).
  No careers partnership, course or pool yet: sign one this month and April's class arrives
  with the month.

Prints the scout's and an engineer's person ids as JSON on its last line.

Usage: uv run --project backend python tools/e2e_m70_save.py talent <save dir> <name>
"""

from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path
from typing import Final

import e2e_m38_save as m38
from tst.balance import fixtures
from tst.balance import m70 as script
from tst.balance.game import Game
from tst.config import Settings
from tst.db.repository import create_save, ledger_balances, open_session
from tst.loader import LoadedData, load_all
from tst.sim.calendar import ym_to_turn
from tst.sim.state import with_company
from tst.sim.talent.scouts import JUDGEMENT, SCOUT_ROLE

SEED: Final = 70
COMPANY: Final = "Scout & Co"
STAGE: Final = 3  # a scale-up: executive seats open (the team has a CTO)
EXTRA_CASH: Final = 1_000_000_000_00  # $1B of funding (equity)
SCOUT_EYE: Final = 16.0  # judgement of talent: a good scout (the brief's T1 scout)
YEAR, MONTH = 2012, 4  # April: a careers partnership signed now shows this April's class


def _game(data: LoadedData) -> Game:
    m38.SEED, m38.COMPANY, m38.STAGE, m38.EXTRA_CASH = SEED, COMPANY, STAGE, EXTRA_CASH
    game = m38._played(data, YEAR)
    while game.state.turn < ym_to_turn(YEAR, MONTH):
        game.turn()
    game.state = with_company(game.state, replace(game.state.player, stage=STAGE))
    return game


def make(save_dir: Path, name: str, data: LoadedData) -> dict[str, int]:
    path = create_save(
        name, SEED, "funded_spinout", company_name=COMPANY, data=data, save_dir=save_dir
    )
    with open_session(path) as session:
        start = dict(ledger_balances(session))
    game = _game(data)
    scout = script._plant(game, SCOUT_ROLE, "senior", 0, {JUDGEMENT: SCOUT_EYE})
    engineer = script._plant(game, "software_engineer", "mid", 1, {})
    m38._write(path, game.state, game.balances, start)
    fixtures.finish(path, data, team=True, stage=STAGE)
    return {"scout": scout, "engineer": engineer}


def main(argv: list[str]) -> int:
    if len(argv) != 4 or argv[1] != "talent":
        print(__doc__)
        return 2
    data = load_all(Settings().data_dir)
    print(json.dumps(make(Path(argv[2]), argv[3], data)))
    return 0


if __name__ == "__main__":
    import e2e_cache  # M59: CI keeps the saves it builds (tools/e2e_cache.py)

    sys.exit(e2e_cache.run(__file__, sys.argv[1:], lambda: main(sys.argv)))
