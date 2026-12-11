"""M60c TEMPORARY (removed before merge): time a save's next 12 months month by month, after
two warm-up months, on a fresh copy, with this checkout's engine. Run from a checkout's
backend/ with its own environment; prints one JSON line.

    uv run python ../tools/m60c_ab.py <save> <label> [months, 12]
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("TST_LLM_ADAPTER", "mock")
sys.path.insert(0, os.getcwd())

from tests.conftest import DATA_DIR  # noqa: E402
from tests.helpers import answer_critical, continue_at_end  # noqa: E402
from tst.db import backup, migrate  # noqa: E402
from tst.db.repository import load_state, open_session, run_turn  # noqa: E402
from tst.loader import load_all  # noqa: E402


def main() -> None:
    src, label = Path(sys.argv[1]), sys.argv[2]
    count = int(sys.argv[3]) if len(sys.argv) > 3 else 12
    loaded = load_all(DATA_DIR)
    folder = Path(tempfile.mkdtemp())
    path = folder / src.name
    shutil.copy(src, path)
    migrate.ensure_current(path)
    continue_at_end(path, loaded)
    for _ in range(2):
        answer_critical(path, loaded)
        run_turn(path, loaded)
    months: dict[int, float] = {}
    for _ in range(count):
        with open_session(path) as session:
            turn = load_state(session).turn
        answer_critical(path, loaded)
        start = time.perf_counter()
        run_turn(path, loaded)
        months[turn] = time.perf_counter() - start
    backup.periodic_backups(path)  # the year's backup written before the copy goes
    shutil.rmtree(folder, ignore_errors=True)
    print("AB " + json.dumps({"label": label, "save": src.name, "months": months}), flush=True)


if __name__ == "__main__":
    main()
