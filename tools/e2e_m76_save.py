"""Create the saves for the M76 Playwright flows (an e2e fixture tool; formulas.md 70). Never used
by the game.

- `deputy <save dir> <name>`: a stage-3 company with two senior recruiters; the first runs Hiring.
- `resign <save dir> <name>`: edits that save: whoever runs Hiring gives notice.
- `fall <save dir> <name>`: the same company with twenty-four more engineers, six of whom leave,
  three a month from the second month on: over 15% of the staff and under a quarter, so only
  M76's rule (70.3) speaks.

Every save has $1B of extra owner's money, so cash never stops a run.

Usage: uv run --project backend python tools/e2e_m76_save.py deputy <save dir> <name>
"""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path
from typing import Final

from tst.balance.fixtures import finish
from tst.balance.game import Game
from tst.balance.m8 import add_staff
from tst.config import Settings
from tst.db.mappers import entry_to_row
from tst.db.repository import (
    create_save,
    ledger_balances,
    load_state,
    open_session,
    run_action,
)
from tst.db.state_io import sync_state
from tst.loader import LoadedData, load_all
from tst.sim.actions import SetAreaOwner
from tst.sim.ledger import CASH, COMMON_EQUITY, LedgerEntry
from tst.sim.state import with_employment

SEED: Final = 76
COMPANY: Final = "Handover Co"
STAGE: Final = 3  # a scale-up: senior people may run areas
CASH_CENTS: Final = 1_000_000_000_00
ENGINEERS: Final = 24
LEAVERS: Final = 6
A_MONTH: Final = 3


def _company(save_dir: Path, name: str, data: LoadedData, engineers: int = 0) -> Path:
    path = create_save(
        name, SEED, "ex_big_tech_founders", company_name=COMPANY, data=data, save_dir=save_dir
    )
    funding = LedgerEntry.transfer(
        turn=0, entity_id=1, memo="Funding", debit=CASH, credit=COMMON_EQUITY, amount=CASH_CENTS
    )
    with open_session(path) as session, session.begin():
        session.add(entry_to_row(funding))
    with open_session(path) as session, session.begin():
        before = load_state(session)
        game = Game(data, before, dict(ledger_balances(session)))
        recruiters = add_staff(game, "recruiter", "senior", 2)
        for i, pid in enumerate(add_staff(game, "software_engineer", "mid", engineers)):
            if i < LEAVERS:
                e = game.state.employment_of(pid)
                assert e is not None
                leaving = replace(e, status="notice", end_turn=i // A_MONTH + 2, end_reason="resigned")
                game.state = with_employment(game.state, leaving)
        sync_state(session, before, game.state)
    finish(path, data, stage=STAGE)
    run_action(path, data, SetAreaOwner(1, "hiring", recruiters[0]))
    return path


def resign(path: Path) -> None:
    with open_session(path) as session, session.begin():
        before = load_state(session)
        owner = next(o for o in before.area_owners if o.area == "hiring")
        e = before.employment_of(owner.person_id)
        assert e is not None
        leaving = replace(e, status="notice", end_turn=before.turn + 1, end_reason="resigned")
        sync_state(session, before, with_employment(before, leaving))


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[0] not in ("deputy", "fall", "resign"):
        print(__doc__)
        return 2
    save_dir, name = Path(argv[1]), argv[2]
    if argv[0] == "resign":
        resign(save_dir / f"{name}.tst.sqlite")
        return 0
    data = load_all(Settings().data_dir)
    print(_company(save_dir, name, data, ENGINEERS if argv[0] == "fall" else 0))
    return 0


if __name__ == "__main__":
    import e2e_cache  # M59: CI keeps the saves it builds (tools/e2e_cache.py)

    sys.exit(e2e_cache.run(__file__, sys.argv[1:], lambda: main(sys.argv[1:])))
