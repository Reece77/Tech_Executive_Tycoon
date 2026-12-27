"""Create saves for the M77 Playwright flows (an e2e fixture tool). Never used by the game.

- `board <save dir> <name> <confidence>`: M13's `eligible` company (ready for an IPO) with an
  investor and an independent director at <confidence> and a year of expectations it is behind
  on. No room below the published line (leniency 0), so what the screen says is what the board
  answers.
- `contract <save dir> <name>`: a new company with an engineer whose contract is up for renewal
  and whom a rival approached this month, telling the player. The rival is one that, on this
  save's seed, meets a release fee of a year's pay and whose offer they take next month. Prints
  `{"person": id, "rival": name}`.

Usage: uv run --project backend python tools/e2e_m77_save.py <mode> <save dir> <name> [...]
"""

from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path
from typing import Final

from e2e_m13_save import _edit, eligible
from tst.balance import fixtures
from tst.config import Settings
from tst.db.repository import create_save
from tst.loader import LoadedData, load_all
from tst.sim.finance.board import _add_seat
from tst.sim.finance.board_models import BoardState, BoardYear
from tst.sim.people.ambitions import put_record
from tst.sim.people.career_phase import careers_month
from tst.sim.people.careers import ApproachNote, ContractClauses
from tst.sim.people.clauses import put_clauses
from tst.sim.rivals.models import PoachApproach
from tst.sim.rivals.poaching import answer_approaches
from tst.sim.rng import RngFactory
from tst.sim.state import GameState, with_approach, with_seat

SEED: Final = 77
SALARY: Final = 12_000_000
OFFER: Final = 3  # x their pay: an offer no one turns down


def board(save_dir: Path, name: str, confidence: float, data: LoadedData) -> None:
    path = eligible(save_dir, name, data)

    def seated(state: GameState) -> GameState:
        rng, b, d = RngFactory(state.save_meta.master_seed), data.balance, data.game_data
        firm = d.investors[0].key
        for kind, by in (("investor", firm), ("independent", None)):
            state = _add_seat(state, 1, kind, rng, b, d, round_id=None, firm=by)  # type: ignore[arg-type]
        for seat in state.board(1):
            if seat.confidence is not None:
                state = with_seat(state, replace(seat, confidence=confidence))
        year = BoardYear(
            company_id=1,
            year=2010,
            set_turn=state.turn,
            money_kind="margin",
            money_target=0.1,
            milestone="region",
            leniency=0.0,
            growth_target=1.2,
            growth_now=0.5,
            money_now=0.12,
            warned=("deal",),  # so the IPO's line is the one it warns of
        )
        return state.evolve(board_room=BoardState(years=(year,)))

    _edit(path, seated)


def contract(save_dir: Path, name: str, data: LoadedData) -> str:
    path = create_save(
        name, SEED, "funded_spinout", company_name="Lark", data=data, save_dir=save_dir
    )
    found: dict[str, object] = {}
    b, d = data.balance, data.game_data

    def approached(state: GameState) -> GameState:
        state, (person,) = fixtures.hire(
            state, data, "software_engineer", "mid", 1, "Core", SALARY, SEED
        )
        rng = RngFactory(state.save_meta.master_seed)
        state, _ = careers_month(state, rng, b, d)
        due = state.careers.record(person)
        assert due is not None
        state = put_record(state, replace(due, contract_until=state.turn))
        for rival in (c for c in state.companies if not c.is_player):
            approach = PoachApproach(1, rival.id, person, SALARY * OFFER, state.turn)
            asked = with_approach(state, approach)
            note = ApproachNote(1, True, rival.id, state.turn)
            asked = asked.evolve(careers=replace(asked.careers, notes=(note,)))
            clause = ContractClauses(person, 1, state.turn, state.turn + 24, release_cents=SALARY)
            next_month = replace(put_clauses(asked, clause, person), turn=state.turn + 1)
            after, _ = answer_approaches(next_month, rng, b, d)
            if after.approaches[0].status == "accepted":
                found.update(person=person, rival=rival.name)
                return asked
        raise AssertionError("no rival meets the fee on this seed")

    _edit(path, approached)
    fixtures.finish(path, data)  # the knowledge records the person view reads
    return json.dumps(found)


def main(argv: list[str]) -> int:
    data = load_all(Settings().data_dir)
    if len(argv) == 5 and argv[1] == "board":
        board(Path(argv[2]), argv[3], float(argv[4]), data)
        return 0
    if len(argv) == 4 and argv[1] == "contract":
        print(contract(Path(argv[2]), argv[3], data))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    import e2e_cache  # M59: CI keeps the saves it builds (tools/e2e_cache.py)

    sys.exit(e2e_cache.run(__file__, sys.argv[1:], lambda: main(sys.argv)))
