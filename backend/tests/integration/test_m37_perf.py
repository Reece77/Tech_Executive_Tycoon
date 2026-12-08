"""M37's target 5 (docs/formulas.md 52.5) on the CI runner: from a full_integrator dynasty save
with a family at January 2069 (tools/v6_save.py, built by the weekly-m37 job), no month over
Reece's rule since M60 (tests/calibration.py MONTH_S): the median and the worst month under
1,000 ms runner-adjusted (the raw time over M35a's runner ratio), and the save at most 400 MB
raw (M45). Runs only where TST_M37_SAVE names the save; it copies the save and never changes it."""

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
        not os.environ.get("TST_M37_SAVE"), reason="needs TST_M37_SAVE (tools/v6_save.py)"
    ),
]

MAX_BYTES = 400 * 1024 * 1024  # 400 MB
WARM_UP = 2
MONTHS = 10  # March to December 2069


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


def test_a_2069_month_and_the_save_size(tmp_path: Path, loaded: LoadedData) -> None:
    source = Path(os.environ["TST_M37_SAVE"])
    size = source.stat().st_size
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
    assert state.turn >= ym_to_turn(2069, 1) and not state.ended, state.turn
    t = time_months(copy, lambda path: _months(path, loaded))
    report = (
        f"M37: from {state.turn} ({len(state.staff(1))} staff) a 2069 month "
        f"{statistics.median(t.raw) * 1000:.0f} ms median, {max(t.raw) * 1000:.0f} ms at most "
        f"of each month's median wall time; save {size / 2**20:.0f} MB; {t.note()}; guard: "
        f"adjusted median {t.median * 1000:.0f} ms and worst {t.worst * 1000:.0f} ms against "
        f"{MONTH_S * 1000:.0f} ms"
    )
    print(report)
    warnings.warn(TurnTime(report), stacklevel=1)
    assert size <= MAX_BYTES, report
    assert t.median < MONTH_S, report
    assert t.worst < MONTH_S, report
