"""Create saves for the M65 Playwright flows (an e2e fixture tool; never used by the game).

- `telecom <save dir> <name>`: M53's telecom save (Nova, a stage-4 devices and chips group in
  January 2018; tools/e2e_m53_save.py), with Telecom announced in that month as the turn
  announces a system the month its condition first holds (tst.db.unlocks.announce: one `unlock`
  inbox item, with the condition's own reason). M53's builder writes the state without playing
  the month that opened Telecom, so no item announced it; a guided game shows its first-unlock
  card for a system announced within the last three months.

Usage: uv run --project backend python tools/e2e_m65_save.py telecom <save dir> <name>
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Final

import e2e_m53_save as m53
from tst.config import Settings
from tst.db import unlocks as unlocks_db
from tst.db.repository import open_session, read_state
from tst.loader import LoadedData, load_all
from tst.sim import unlocks

SYSTEM: Final = "telecom"


def make(save_dir: Path, name: str, data: LoadedData) -> Path:
    path = m53.make(save_dir, name, data, "telecom")
    with open_session(path) as session, session.begin():
        state = read_state(session)
        reason = unlocks.conditions(state, data.balance, data.game_data).get(SYSTEM)
        if reason is None:
            raise SystemExit("Telecom is not open in M53's telecom save")
        if SYSTEM not in unlocks_db.announced(session, state.player.id):
            session.add(
                unlocks_db._row(state.player.id, state.turn, unlocks.BY_KEY[SYSTEM], reason)
            )
    return path


def main(argv: list[str]) -> int:
    if len(argv) != 4 or argv[1] != "telecom":
        print(__doc__)
        return 2
    data = load_all(Settings().data_dir)
    print(make(Path(argv[2]), argv[3], data))
    return 0


if __name__ == "__main__":
    import e2e_cache  # M59: CI keeps the saves it builds (tools/e2e_cache.py)

    sys.exit(e2e_cache.run(__file__, sys.argv[1:], lambda: main(sys.argv)))
