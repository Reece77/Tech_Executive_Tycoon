"""Create and edit saves for the M78 Playwright flows (an e2e fixture tool). Never used by the
game.

- `runway <save dir> <name>`: Fin, tools/e2e_m54_save.py's stage-4 fintech group with a chartered
  North American bank ("rates", January 2022), whose own cash is then cut to about two and a half
  months of its burn and one month played: its bank makes money and the company is warned.
- `advance <save dir> <name> <months>`: as tools/e2e_m54_save.py.

The spectrum and MVNO flows use tools/e2e_m53_save.py's saves.

Usage: uv run --project backend python tools/e2e_m78_save.py <mode> <save dir> <name> [months]
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Final

import e2e_m38_save as m38
import e2e_m54_save as m54
from tst.balance import fixtures
from tst.config import Settings
from tst.db.repository import create_save, ledger_balances, open_session
from tst.loader import LoadedData, load_all
from tst.sim.finance.statements import projected_net_burn
from tst.sim.ledger import USD

MONTHS_LEFT: Final = 2.5  # of the company's burn, before the month that warns it


def runway(save_dir: Path, name: str, data: LoadedData) -> Path:
    path = create_save(
        name, m54.SEED, "funded_spinout", company_name=m54.COMPANY, data=data, save_dir=save_dir
    )
    with open_session(path) as session:
        start = dict(ledger_balances(session))
    game = m54._state("rates", data)
    player = game.state.player.id
    recent = game.state.player.burn_history[-3:]
    burn = max(
        projected_net_burn(game.state, player, data.balance, data.game_data),
        sum(recent) // max(1, len(recent)),
    )
    game.balances = {**game.balances, (player, m54.CASH, USD): round(burn * MONTHS_LEFT)}
    game.turn()
    if not game.state.scale.warned(player):
        raise RuntimeError("the company is not warned: its bank or its burn changed")
    m38._write(path, game.state, game.balances, start)
    fixtures.finish(path, data, team=True, stage=m54.STAGE)
    return path


def main(argv: list[str]) -> int:
    if len(argv) < 4 or argv[1] not in ("runway", "advance"):
        print(__doc__)
        return 2
    if (argv[1] == "advance") != (len(argv) == 5):
        print(__doc__)
        return 2
    data = load_all(Settings().data_dir)
    if argv[1] == "advance":
        m38.advance(Path(argv[2]), argv[3], data, int(argv[4]))
        return 0
    print(runway(Path(argv[2]), argv[3], data))
    return 0


if __name__ == "__main__":
    import e2e_cache  # M59: CI keeps the saves it builds (tools/e2e_cache.py)

    sys.exit(e2e_cache.run(__file__, sys.argv[1:], lambda: main(sys.argv)))
