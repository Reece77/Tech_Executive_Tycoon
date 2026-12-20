"""M71 sub-task 2 (playtest 7, P2 and Pc13): Until needed and Holiday stop when something
starts while the player is away (formulas.md 42.7).

P2: pt-telecom's Until needed ran from July 2018 to June 2023 while Nova Mobile lost its team
and its network sat idle, with nothing in Needs you or What next. Here a live product nobody
works on starts to rot in the first month played: both modes stop there and say why.
"""

from __future__ import annotations

from pathlib import Path

from tests.helpers import answer_events, fund_save, with_product
from tst.db.repository import continue_until_detail, create_save, open_session
from tst.db.state_io import load_state, sync_state
from tst.holiday import reason_text, run_holiday
from tst.loader import LoadedData


def _save(tmp_path: Path, loaded: LoadedData) -> Path:
    path = create_save(
        "stops", 7, "ex_big_tech_founders", company_name="Nova", data=loaded, save_dir=tmp_path
    )
    with open_session(path) as session:
        old = load_state(session)
        # a live product no unit works on, not yet found rotting (phase 3 finds it next month)
        new = with_product(old, name="Nova Mobile", root=False)
        sync_state(session, old, new)
        session.commit()
    fund_save(path, 10**12)  # no runway stop
    return path


def test_until_needed_stops_when_a_product_loses_its_team(
    tmp_path: Path, loaded: LoadedData
) -> None:
    path = _save(tmp_path, loaded)
    out = continue_until_detail(path, loaded)
    assert (out.months_played, out.reason) == (1, "warning")
    assert out.detail is not None and out.detail.startswith("Nobody is working on Nova Mobile")
    # pressed again with the product still unstaffed, it is known and does not stop at once
    answer_events(path, loaded)  # the month's event also waits for the player
    again = continue_until_detail(path, loaded, max_months=2)
    assert "Nova Mobile" not in (again.detail or "")


def test_a_holiday_stops_and_its_summary_says_why(tmp_path: Path, loaded: LoadedData) -> None:
    path = _save(tmp_path, loaded)
    result = run_holiday(path, loaded, 6, "critical")
    assert (result.months_played, result.reason) == (1, "warning")
    assert reason_text(result.reason, result.detail).startswith("nobody is working on Nova Mobile")
    with open_session(path) as session:
        state = load_state(session)
    (product,) = [p for p in state.company_products(1) if p.name == "Nova Mobile"]
    assert product.rotting
