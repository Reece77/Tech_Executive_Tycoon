"""M30's guard on the CI runner (docs/tasks/M30-performance-at-scale.md sub-tasks 2-3), under
Reece's rule since M60 (tests/calibration.py MONTH_S): from a 2039 save, the median month and
the worst month under 1,000 ms runner-adjusted, and 12 months of Holiday within 12 x 1,000 ms
adjusted. The save is V6's (tools/v6_save.py, built by the weekly workflow's V6 jobs:
research_heavy, and full_integrator in weekly-v6-integrator), so this runs only where
TST_V6_SAVE names it; it copies the save and never changes it."""

from __future__ import annotations

import os
import shutil
import statistics
import time
import warnings
from pathlib import Path

import pytest

from tests.calibration import MONTH_S, REFERENCE_S, adjusted, calibrate, time_months
from tests.helpers import answer_critical, continue_at_end
from tests.integration.test_product_perf import TurnTime
from tst import holiday
from tst.db import migrate
from tst.db.repository import load_state, open_session, run_turn
from tst.loader import LoadedData

pytestmark = [
    pytest.mark.timing,
    pytest.mark.weekly,
    pytest.mark.skipif(
        not os.environ.get("TST_V6_SAVE"), reason="needs TST_V6_SAVE (tools/v6_save.py)"
    ),
]

HOLIDAY_MONTHS = 12  # a Holiday year, each month within MONTH_S (M60)
WARM_UP = 2
MONTHS = 12


def _answer(path: Path, loaded: LoadedData) -> None:
    """What stops a Holiday: blocking events with their first choice, proposals approved (or
    declined when the rules refuse them), as tools/bench.py does."""
    from tst.db.repository import read_session, read_state, run_action
    from tst.sim.actions import ChooseEvent
    from tst.sim.actions.authority import AnswerProposal
    from tst.sim.errors import SimError
    from tst.sim.events.effects import blocking_events

    for _ in range(20):
        with read_session(path) as session:
            state = read_state(session)
        founder = state.founder_of(state.player.id)
        actor = founder.id if founder is not None else 1
        todo: list[object] = [
            ChooseEvent(actor, e.id, e.choices[0].key) for e in blocking_events(state) if e.choices
        ]
        todo += [
            AnswerProposal(actor, p.id, True) for p in state.pending_proposals(state.player.id)
        ]
        if not todo:
            return
        for action in todo:
            try:
                run_action(path, loaded, action)  # type: ignore[arg-type]
            except SimError:
                if isinstance(action, AnswerProposal):
                    run_action(path, loaded, AnswerProposal(actor, action.proposal_id, False))


def _copy(tmp_path: Path, name: str) -> Path:
    source = Path(os.environ["TST_V6_SAVE"])
    folder = tmp_path / name
    folder.mkdir()
    path = folder / source.name
    shutil.copy(source, path)
    migrate.ensure_current(path)  # as the app does when it opens a save
    return path


def test_a_2039_month_and_a_holiday_year(tmp_path: Path, loaded: LoadedData) -> None:
    copies = iter(range(1, 100))

    def months(path: Path) -> list[float]:  # M59b: each run from a fresh copy: the same months
        continue_at_end(path, loaded)  # M37 (52.1): playing on past December 2039
        for _ in range(WARM_UP):
            answer_critical(path, loaded)
            run_turn(path, loaded)
        out = []
        for _ in range(MONTHS):
            answer_critical(path, loaded)
            start = time.perf_counter()
            run_turn(path, loaded)
            out.append(time.perf_counter() - start)
        return out

    first_copy = _copy(tmp_path, "state")
    with open_session(first_copy) as session:
        state = load_state(session)
    shutil.rmtree(first_copy.parent)
    t = time_months(lambda: _copy(tmp_path, f"turns{next(copies)}"), months)
    workload = calibrate()
    ratio = workload / REFERENCE_S

    path = _copy(tmp_path, "holiday")
    continue_at_end(path, loaded)
    played, spent = 0, 0.0
    while played < MONTHS:
        _answer(path, loaded)
        start = time.perf_counter()
        out = holiday.run_holiday(path, loaded, MONTHS - played, "critical")
        spent += time.perf_counter() - start
        played += max(out.months_played, 1)
    report = (
        f"M30: from {state.turn} ({len(state.staff(1))} staff) a month "
        f"{statistics.median(t.raw) * 1000:.0f} ms median, {max(t.raw) * 1000:.0f} ms at most of "
        f"each month's median wall time; {t.note()}; 12 months of Holiday {spent:.1f} s; "
        f"guard: adjusted median {t.median * 1000:.0f} ms and worst {t.worst * 1000:.0f} ms "
        f"against {MONTH_S * 1000:.0f} ms, Holiday {adjusted(spent, workload):.1f} s adjusted "
        f"against {HOLIDAY_MONTHS * MONTH_S:.0f} s (runner x{ratio:.2f})"
    )
    print(report)
    warnings.warn(TurnTime(report), stacklevel=1)
    assert t.median < MONTH_S, report
    assert t.worst < MONTH_S, report
    assert adjusted(spent, workload) <= HOLIDAY_MONTHS * MONTH_S, report
