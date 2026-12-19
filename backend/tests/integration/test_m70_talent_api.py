"""M70's API (docs/formulas.md 69.9; CLAUDE.md section 8). An April 2012 save with cash, a talent
scout and an engineer: the talent route and its actions answer (assign the scout, sign a careers
partnership, see April's class, take an intern, offer a graduate place, watch a student for three
months as their report narrows, book a course, set a budget), and no true attribute, potential,
report bias or rival shortlist is served."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import text

from tests.helpers import answer_events, make_person, with_employee
from tests.integration.test_api_hiring import Client
from tst.api.app import create_app
from tst.config import Settings, get_settings
from tst.db.mappers import entry_to_row
from tst.db.repository import create_save, open_session
from tst.db.state_io import load_state, sync_state
from tst.loader import LoadedData
from tst.sim.calendar import ym_to_turn
from tst.sim.ledger import CASH, COMMON_EQUITY, LedgerEntry
from tst.sim.talent.scouts import SCOUT_ROLE

APR_2012 = ym_to_turn(2012, 4)


def _save(tmp_path: Path, loaded: LoadedData) -> tuple[Path, int, int]:
    path = create_save(
        "talent", 7, "funded_spinout", company_name="Ada Co", data=loaded, save_dir=tmp_path
    )
    with open_session(path) as session:
        old = load_state(session)
        new = replace(old, turn=APR_2012)
        scout, ids = new.next_ids.take("person")
        new = new.evolve(next_ids=ids)
        new = with_employee(
            loaded, new, make_person(loaded, scout, role=SCOUT_ROLE, level="senior"), 9_000_000
        )
        engineer, ids = new.next_ids.take("person")
        new = new.evolve(next_ids=ids)
        new = with_employee(loaded, new, make_person(loaded, engineer), 10_000_000)
        sync_state(session, old, new)
        cash = LedgerEntry.transfer(
            turn=new.turn - 1,
            entity_id=new.player.id,
            memo="Test funding",
            debit=CASH,
            credit=COMMON_EQUITY,
            amount=1_000_000_000_00,
        )
        session.add(entry_to_row(cash))
        session.execute(text("UPDATE save_meta SET current_turn = :t"), {"t": APR_2012})
        session.commit()
    return path, scout, engineer


def _width(r: dict[str, int]) -> int:
    return r["max"] - r["min"]


def test_talent_routes_actions_and_hidden_values(tmp_path: Path, loaded: LoadedData) -> None:
    saves = tmp_path / "saves"
    path, scout, engineer = _save(saves, loaded)
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(save_dir=saves)
    shown: list[str] = []
    with TestClient(app) as c:
        api = Client(c)
        base = f"/api/saves/{path.name.removesuffix('.tst.sqlite')}"
        act = f"{base}/talent/actions"
        t = api.get(f"{base}/talent")
        assert [s["person_id"] for s in t["scouts"]] == [scout]
        assert t["scouts"][0]["region"] is None and len(t["universities"]) >= 40
        assert all(r["word"] for r in t["regions"])
        api.post(act, {"kind": "assign_scout", "scout_id": scout}, 400)  # a region is needed
        t = api.post(act, {"kind": "assign_scout", "scout_id": scout, "region": "north_america"})
        assert t["scouts"][0]["region"] == "north_america"
        stanford = next(u for u in t["universities"] if u["key"] == "stanford")
        t = api.post(
            act, {"kind": "sign_partnership", "university": "stanford", "partnership": "careers"}
        )
        assert next(u for u in t["universities"] if u["key"] == "stanford")["careers"]
        assert stanford["careers_fee_cents"] > 0
        # April's class arrives in April's month: the player acts on it from May.
        answer_events(path, loaded)
        api.post(f"{base}/advance")
        t = api.get(f"{base}/talent")
        students = [p for p in t["prospects"] if p["source"] == "student"]
        graduates = [p for p in t["prospects"] if p["source"] == "graduate"]
        assert students and graduates, "a careers partnership shows the April class"
        intern = students[0]
        t = api.post(act, {"kind": "take_intern", "person_id": intern["person_id"]})
        assert [i["person_id"] for i in t["interns"]] == [intern["person_id"]]
        api.post(act, {"kind": "take_intern", "person_id": graduates[0]["person_id"]}, 400)
        t = api.post(act, {"kind": "offer_place", "person_id": graduates[0]["person_id"]})
        assert t["places"][0]["status"] == "pending" and t["places"][0]["joins"] == "Sep 2012"
        watched = students[-1]["person_id"]
        api.post(act, {"kind": "shortlist", "person_id": watched})
        t = api.post(act, {"kind": "watch", "scout_id": scout, "person_id": watched})
        widths = []
        for _ in range(3):
            answer_events(path, loaded)
            api.post(f"{base}/advance")
            t = api.get(f"{base}/talent")
            shown.append(json.dumps(t))
            p = next(x for x in t["prospects"] if x["person_id"] == watched)
            (report,) = [r for r in p["reports"] if r["scout_id"] == scout]
            widths.append((report["months"], _width(report["potential"])))
        assert [m for m, _ in widths] == [1, 2, 3]
        assert widths[-1][1] < widths[0][1], "a watched report narrows"
        assert (
            widths[-1][1]
            <= next(x for x in t["prospects"] if x["person_id"] == watched)["potential"]["max"]
            - next(x for x in t["prospects"] if x["person_id"] == watched)["potential"]["min"]
        )
        # training: a course and a budget, and its Explain
        level = t["course_levels"][0]["key"]
        api.post(
            act,
            {"kind": "book_course", "person_id": engineer, "family": "nope", "level": level},
            400,
        )
        t = api.post(
            act,
            {
                "kind": "book_course",
                "person_id": engineer,
                "family": t["families"][0],
                "level": level,
            },
        )
        assert [x["person_id"] for x in t["courses"]] == [engineer]
        unit = t["units"][0]["unit_id"] if t["units"] else None
        if unit is not None:
            t = api.post(
                act, {"kind": "set_training_budget", "unit_id": unit, "cents_year": 2_000_000}
            )
            assert t["budgets"][0]["cents_year"] == 2_000_000
        explain = api.get(f"{base}/explain/training_spend")
        assert explain["items"]
        shown.append(json.dumps(t))
        with open_session(path) as session:
            state = load_state(session)
    # hidden values: no bias, shortlist or true potential reaches the API
    blob = "\n".join(shown)
    for word in ("bias", "shortlists", "ca_mark", "growing", "potential_ability"):
        assert f'"{word}' not in blob, word
    for r in state.talent.reports:
        assert repr(r.bias_pa) not in blob and repr(r.bias_skill) not in blob
    for p in state.people:
        if state.talent.entry(state.player.id, p.id) is not None:
            assert f"{p.potential_ability:.4f}" not in blob
