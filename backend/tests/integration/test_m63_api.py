"""M63 API (docs/formulas.md 68.10): a person's career page, the team's chemistry, mentor
pairs, and a contract talk at renewal through the negotiations routes. Every response passes
the hidden-field check (ADR-0007, CAREER_FORBIDDEN_NAMES) in Client.call."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from tests.integration.test_api_hiring import BASE, Client, hiring_client
from tst.config import Settings
from tst.db import repository
from tst.db.state_io import load_state, sync_state
from tst.sim.people.ambitions import put_record


def _staffed(api: Client) -> list[int]:
    api.post(
        f"{BASE}/recruitment/searches", {"role": "software_engineer", "channel": "job_post"}, 201
    )
    api.post(f"{BASE}/advance")
    for c in api.get(f"{BASE}/recruitment/candidates")[:4]:
        api.post(f"{BASE}/recruitment/candidates/{c['person_id']}/interview")
        api.post(
            f"{BASE}/recruitment/candidates/{c['person_id']}/offer",
            {"salary_cents": c["candidacy"]["salary_expectation_cents"] * 2, "equity_bp": 0},
            201,
        )
    api.post(f"{BASE}/advance")
    api.post(f"{BASE}/advance")
    staff = [p["person_id"] for p in api.get(f"{BASE}/people") if not p["is_founder"]]
    assert staff
    return staff


def test_career_chemistry_mentor_and_a_renewal_talk(tmp_path: Path) -> None:
    with hiring_client(tmp_path) as api:
        staff = _staffed(api)
        pid = staff[0]
        career = api.get(f"{BASE}/people/{pid}/career")
        assert career["person_id"] == pid and career["contract_until"] is not None
        assert not career["renewal_due"] and career["occasions"] == []
        assert career["mentor"] is None and isinstance(career["reasons_year"], list)
        chemistry = api.get(f"{BASE}/org/chemistry")
        assert chemistry and {u["band"] for u in chemistry} <= {
            "poor", "weak", "neutral", "good", "strong",
        }  # fmt: skip
        founder = next(p for p in api.get(f"{BASE}/people") if p["is_founder"])
        api.get(f"{BASE}/people/{founder['person_id']}/career")  # on staff: shown
        if len(staff) > 1:  # two juniors or mids: a mentor is senior or above
            api.post(f"{BASE}/people/{staff[1]}/mentor", {"mentor_id": pid}, 400)
        api.post(
            f"{BASE}/negotiations",
            {"kind": "contract", "params": {"occasion": "renewal", "person_id": pid}},
            400,
        )
        path = repository.existing_save_path(
            Settings(save_dir=tmp_path / "saves").resolved_save_dir(), "m1b"
        )
        with repository.open_session(path) as session, session.begin():
            state = load_state(session)
            record = state.careers.record(pid)
            assert record is not None
            sync_state(
                session, state, put_record(state, replace(record, contract_until=state.turn))
            )
        career = api.get(f"{BASE}/people/{pid}/career")
        assert career["renewal_due"] and career["occasions"] == ["renewal"]
        talks = api.post(
            f"{BASE}/negotiations",
            {"kind": "contract", "params": {"occasion": "renewal", "person_id": pid, "term": 36}},
        )
        assert talks["status"] == "open" and "renewal" in talks["subject"]
        done = api.post(f"{BASE}/negotiations/{talks['negotiation_id']}/skip")
        assert done["status"] in ("skipped", "agreed")
        career = api.get(f"{BASE}/people/{pid}/career")
        assert not career["renewal_due"] and career["contract_until"] > 0
