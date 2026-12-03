"""M52's 66.4 target 4 on the CI runner: from M45's dynasty game continued in sandbox to December
2100 (tools/m52_save.py), Reece's rule since M60 (tests/calibration.py MONTH_S): the median and
the worst of ten months under 1,000 ms runner-adjusted. Runs only where TST_M52_SAVE names the
save; it copies the save and never changes it."""

from __future__ import annotations

import os
import shutil
import statistics
import time
import warnings
from pathlib import Path

import pytest

from tests.calibration import MONTH_S, time_months
from tests.helpers import answer_critical
from tests.integration.test_product_perf import TurnTime
from tst.db import migrate
from tst.db.repository import load_state, open_session, run_turn
from tst.loader import LoadedData
from tst.sim.calendar import ym_to_turn

pytestmark = [
    pytest.mark.timing,
    pytest.mark.weekly,
    pytest.mark.skipif(
        not os.environ.get("TST_M52_SAVE"), reason="needs TST_M52_SAVE (tools/m52_save.py)"
    ),
]

WARM_UP = 2
MONTHS = 10


def _months(path: Path, loaded: LoadedData) -> list[float]:
    for _ in range(WARM_UP):
        answer_critical(path, loaded)
        run_turn(path, loaded)
    months = []
    for _ in range(MONTHS):
        answer_critical(path, loaded)
        start = time.perf_counter()
        run_turn(path, loaded)
        months.append(time.perf_counter() - start)
    return months


def test_a_2100_month(tmp_path: Path, loaded: LoadedData) -> None:
    source = Path(os.environ["TST_M52_SAVE"])
    copies = iter(range(1, 100))

    def copy() -> Path:  # M59b: each run from a fresh copy of the save, so the same months
        folder = tmp_path / f"run{next(copies)}"
        folder.mkdir()
        path = folder / source.name
        shutil.copy(source, path)
        migrate.ensure_current(path)
        return path

    first_copy = copy()
    with open_session(first_copy) as session:
        state = load_state(session)
    shutil.rmtree(first_copy.parent)
    assert state.turn >= ym_to_turn(2100, 12) and not state.ended, state.turn
    assert state.mode is not None and state.mode.length == "endless"
    t = time_months(copy, lambda path: _months(path, loaded))
    report = (
        f"M52: from {state.turn} ({len(state.companies)} companies) a 2101 month "
        f"{statistics.median(t.raw) * 1000:.0f} ms median, {max(t.raw) * 1000:.0f} ms at most "
        f"of each month's median wall time; {t.note()}; guard: adjusted median "
        f"{t.median * 1000:.0f} ms and worst {t.worst * 1000:.0f} ms against "
        f"{MONTH_S * 1000:.0f} ms"
    )
    print(report)
    warnings.warn(TurnTime(report), stacklevel=1)
    assert t.median < MONTH_S, report
    assert t.worst < MONTH_S, report
