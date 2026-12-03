"""Create a save for the M63 Playwright flows (an e2e fixture tool). Never used by the game.

- `people <save dir> <name>`: a new company in January 2010 with two engineers on staff: the
  first's contract is up for renewal this month, the second has said they want better pay (a
  stated wish, so a one-to-one offers a raise promise). Prints their ids as JSON
  (`{"renewal": id, "wish": id}`).

Usage: uv run --project backend python tools/e2e_m63_save.py people <save dir> <name>
"""

from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path
from typing import Final

from e2e_m13_save import _edit
from tst.balance import fixtures
from tst.config import Settings
from tst.db.repository import create_save
from tst.loader import LoadedData, load_all
from tst.sim.people.ambitions import put_record
from tst.sim.people.career_phase import careers_month
from tst.sim.rng import RngFactory
from tst.sim.state import GameState

SEED: Final = 63
SALARY: Final = 12_000_000


def make(save_dir: Path, name: str, data: LoadedData) -> str:
    path = create_save(
        name, SEED, "funded_spinout", company_name="Lark", data=data, save_dir=save_dir
    )
    found: dict[str, int] = {}

    def staffed(state: GameState) -> GameState:
        state, (renewal, wish) = fixtures.hire(
            state, data, "software_engineer", "mid", 2, "Core", SALARY, 63
        )
        state, _ = careers_month(
            state, RngFactory(state.save_meta.master_seed), data.balance, data.game_data
        )
        due = state.careers.record(renewal)
        said = state.careers.record(wish)
        assert due is not None and said is not None
        state = put_record(state, replace(due, contract_until=state.turn))
        state = put_record(state, replace(said, stated=("money",), stated_turn=state.turn))
        found.update(renewal=renewal, wish=wish)
        return state

    _edit(path, staffed)
    fixtures.finish(path, data)  # the knowledge records the person view reads
    return json.dumps(found)


def main(argv: list[str]) -> int:
    if len(argv) != 4 or argv[1] != "people":
        print(__doc__)
        return 2
    data = load_all(Settings().data_dir)
    print(make(Path(argv[2]), argv[3], data))
    return 0


if __name__ == "__main__":
    import e2e_cache  # M59: CI keeps the saves it builds (tools/e2e_cache.py)

    sys.exit(e2e_cache.run(__file__, sys.argv[1:], lambda: main(sys.argv)))
