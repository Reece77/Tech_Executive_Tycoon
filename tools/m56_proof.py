"""M56's proof of the recorded form (PM ruling 2026-11-29, item 2; docs/tasks/M56-shared-core.md
decision 3): copy a save, play `--months` months through the normal save path (each month one
transaction, critical events answered with their first choice), and after each month print the
M30 digest of the state and ledger balances read back from the save.

Run it on `main`'s code and on the branch's for the same saves: the lines must be identical.
On the branch, M30's digester reads sim-core's types in their recorded form; on `main` it
reads TST's own. The script runs unchanged on both (it uses only what both have).

    uv run --project backend python tools/m56_proof.py <save.tst.sqlite> [--months 3]
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import sys
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent / "backend"


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("save", type=Path)
    p.add_argument("--months", type=int, default=3)
    args = p.parse_args()
    os.environ.setdefault("TST_LLM_ADAPTER", "mock")
    sys.path.insert(0, str(BACKEND))
    sys.path.insert(0, str(BACKEND / "tests"))
    from helpers import answer_critical  # type: ignore[import-not-found]

    from tst.balance import m30
    from tst.db import repository

    data = m30.loaded()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / args.save.name
        shutil.copy2(args.save, path)
        for ext in ("-wal", "-shm"):
            side = args.save.with_name(args.save.name + ext)
            if side.exists():
                shutil.copy2(side, path.with_name(path.name + ext))
        digester = m30.Digester()

        def line() -> str:
            with repository.read_session(path) as session:
                state = repository.load_state(session)
                balances = repository.ledger_balances(session)
            # the branch's digester maps balances' recorded form itself (m30.balances_form);
            # main's has no such step
            form = getattr(m30, "balances_form", lambda b: b)
            s, b = digester.digest(state), digester.digest(form(balances))
            digester.next_month()
            return f"turn {state.turn}: {hashlib.sha256(s + b).hexdigest()}"

        print(f"{args.save.name} {line()}")
        for _ in range(args.months):
            answer_critical(path, data)
            repository.run_turn(path, data)
            print(f"{args.save.name} {line()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
