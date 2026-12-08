"""M67r-B sub-task 5 (review 11 items 15, 17, 18, 31, 38): contract talks.

- Contract talks for a hire and for a poach open, play and finish through the API (item 15;
  M66 wires the button).
- Skip is always available (ADR-0023 point 5, item 17): the agreement's energy is checked when
  the talks open, and a refused Skip rolls back and leaves the talks open.
- The cooldown belongs to the deal, not the person (item 18): a walked renewal doesn't block
  the raise talk the person asked for. A plain raise that meets a raise request answers it.
- A renewal's Skip never cuts pay (ruling 6).
- Crash and race tests for `contract` (item 31), like M57r-B's for the supplier deal.
"""

from __future__ import annotations

import shutil
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.helpers import answer_events, fund_save
from tests.integration.test_api_hiring import BASE, Client
from tst.api.app import create_app
from tst.config import Settings, get_settings
from tst.conversations import service
from tst.db import repository
from tst.db.models import ConversationRow
from tst.db.state_io import load_state, sync_state
from tst.loader import LoadedData
from tst.sim.errors import NegotiationRuleError
from tst.sim.people import contracts
from tst.sim.people.ambitions import put_record
from tst.sim.people.careers_config import OCCASIONS
from tst.sim.state import GameState, with_candidate, with_employment, with_person_state

SAVE = "m1b"


@contextmanager
def _client(save_dir: Path) -> Iterator[Client]:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(save_dir=save_dir)
    with TestClient(app) as c:
        yield Client(c)


def _path(save_dir: Path) -> Path:
    return repository.existing_save_path(Settings(save_dir=save_dir).resolved_save_dir(), SAVE)


def _mutate(save_dir: Path, fn: Callable[[GameState], GameState]) -> None:
    with repository.open_session(_path(save_dir)) as session, session.begin():
        state = load_state(session)
        sync_state(session, state, fn(state))


def _state(save_dir: Path) -> GameState:
    with repository.open_session(_path(save_dir)) as session:
        return load_state(session)


def _advance(api: Client, root: Path, loaded: LoadedData) -> None:
    answer_events(_path(root), loaded)  # as the player must before Continue (M10b)
    api.post(f"{BASE}/advance")


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory, loaded: LoadedData) -> Path:
    """One save, built once: four people hired, two more candidates interviewed (the second
    planted on the poach channel)."""
    root = tmp_path_factory.mktemp("m67rb") / "saves"
    with _client(root) as api:
        api.post(
            "/api/saves",
            {
                "name": SAVE,
                "seed": 11,
                "scenario": "ex_big_tech_founders",
                "company_name": "Test Co",
                "mission": ["ai", "enterprise"],
            },
            status=201,
        )
        fund_save(_path(root), 20_000_000_00)  # payroll never at risk (no event to answer)
        api.post(
            f"{BASE}/recruitment/searches",
            {"role": "software_engineer", "channel": "job_post"},
            201,
        )
        _advance(api, root, loaded)
        for c in api.get(f"{BASE}/recruitment/candidates")[:4]:
            api.post(f"{BASE}/recruitment/candidates/{c['person_id']}/interview")
            api.post(
                f"{BASE}/recruitment/candidates/{c['person_id']}/offer",
                {"salary_cents": c["candidacy"]["salary_expectation_cents"] * 2, "equity_bp": 0},
                201,
            )
        _advance(api, root, loaded)
        _advance(api, root, loaded)
        api.post(
            f"{BASE}/recruitment/searches",
            {"role": "software_engineer", "channel": "job_post"},
            201,
        )
        _advance(api, root, loaded)
        answer_events(_path(root), loaded)
        open_now = api.get(f"{BASE}/recruitment/candidates")
        assert len(open_now) >= 2
        for c in open_now[:2]:
            api.post(f"{BASE}/recruitment/candidates/{c['person_id']}/interview")
    poach = open_now[1]["person_id"]
    _mutate(
        root,
        lambda s: with_candidate(
            s, replace(next(c for c in s.candidates if c.person_id == poach), channel="poach")
        ),
    )
    return root


@pytest.fixture
def save_dir(built: Path, tmp_path: Path) -> Path:
    out = tmp_path / "saves"
    shutil.copytree(built, out)
    return out


def _candidates(save_dir: Path) -> tuple[int, int]:
    state = _state(save_dir)
    mine = [
        c
        for c in state.candidates
        if c.status == "open" and c.company_id == state.player.id and c.interviewed_turn
    ]
    hire = next(c.person_id for c in mine if c.channel != "poach")
    poach = next(c.person_id for c in mine if c.channel == "poach")
    return hire, poach


def _staff(save_dir: Path) -> list[int]:
    state = _state(save_dir)
    return sorted(
        e.person_id
        for e in state.employments
        if e.company_id == state.player.id
        and e.status == "active"
        and not state.person(e.person_id).is_founder
    )


def _set_energy(save_dir: Path, energy: int) -> None:
    def fn(s: GameState) -> GameState:
        founder = s.founder_of(s.player.id)
        assert founder is not None
        return with_person_state(s, replace(s.person_state(founder.id), energy=energy))

    _mutate(save_dir, fn)


def _renewal_due(save_dir: Path, pid: int, **record: Any) -> None:
    def fn(s: GameState) -> GameState:
        r = s.careers.record(pid)
        assert r is not None
        return put_record(s, replace(r, contract_until=s.turn, **record))

    _mutate(save_dir, fn)


def _set_salary(save_dir: Path, pid: int, cents: int) -> None:
    def fn(s: GameState) -> GameState:
        e = s.employment_of(pid)
        assert e is not None
        return with_employment(s, replace(e, salary_cents=cents))

    _mutate(save_dir, fn)


NEG = f"{BASE}/negotiations"


# --- Item 15: hire and poach through the API --------------------------------------------------


@pytest.mark.parametrize("finish", ["skip", "accept"])
def test_hire_and_poach_contract_talks_open_and_finish_through_the_api(
    save_dir: Path, finish: str
) -> None:
    hire, poach = _candidates(save_dir)
    with _client(save_dir) as api:
        # the occasion follows the candidate's channel
        api.post(NEG, {"kind": "contract", "params": {"occasion": "poach", "person_id": hire}}, 400)
        api.post(NEG, {"kind": "contract", "params": {"occasion": "hire", "person_id": poach}}, 400)
        for occasion, pid in (("hire", hire), ("poach", poach)):
            talks = api.post(
                NEG, {"kind": "contract", "params": {"occasion": occasion, "person_id": pid}}
            )
            assert talks["status"] == "open" and f"({occasion})" in talks["subject"]
            listed = api.get(NEG)
            assert talks["negotiation_id"] in [t["negotiation_id"] for t in listed["items"]]
            done = api.post(f"{NEG}/{talks['negotiation_id']}/{finish}")
            assert done["status"] in ("skipped", "agreed")
            hired = _state(save_dir).employment_of(pid)  # an agreed offer is accepted (58.4)
            assert hired is not None and hired.company_id == _state(save_dir).player.id


# --- Item 17: Skip is always available --------------------------------------------------------


def test_the_agreements_energy_is_checked_when_the_talks_open(save_dir: Path) -> None:
    pid = _staff(save_dir)[0]
    _renewal_due(save_dir, pid)
    _set_energy(save_dir, 1)  # a raise costs founder.energy_cost.give_raise (2)
    with _client(save_dir) as api:
        refused = api.client.post(
            NEG, json={"kind": "contract", "params": {"occasion": "renewal", "person_id": pid}}
        )
        assert refused.status_code >= 400 and "energy" in refused.text
    assert not _rows(save_dir)  # nothing opened


def test_a_refused_skip_rolls_back_and_the_talks_stay_open(save_dir: Path) -> None:
    """Review 11 F19: the founder spent the energy elsewhere after the talks opened. Skip was
    closed `failed` with a six-month cooldown; now it is refused, nothing is written, the talks
    stay open, and Skip works once the energy is back."""
    pid = _staff(save_dir)[0]
    _set_salary(save_dir, pid, 1_000_00)  # Skip raises their pay: a raise, with its energy
    _renewal_due(save_dir, pid)
    before = _contract_until(save_dir, pid)
    with _client(save_dir) as api:
        talks = api.post(
            NEG, {"kind": "contract", "params": {"occasion": "renewal", "person_id": pid}}
        )
        tid = talks["negotiation_id"]
        _set_energy(save_dir, 0)
        refused = api.client.post(f"{NEG}/{tid}/skip")
        assert refused.status_code >= 400 and "energy" in refused.text
        again = api.get(f"{NEG}/{tid}")
        assert again["status"] == "open" and again.get("cooldown_until") is None
        assert _contract_until(save_dir, pid) == before
        e = _state(save_dir).employment_of(pid)
        assert e is not None and e.salary_cents == 1_000_00
        _set_energy(save_dir, 60)
        done = api.post(f"{NEG}/{tid}/skip")
        assert done["status"] == "skipped"
        signed = _contract_until(save_dir, pid)
        assert signed is not None and before is not None and signed > before


# --- Item 18: raise requests ------------------------------------------------------------------


def _rows(save_dir: Path) -> list[ConversationRow]:
    with repository.open_session(_path(save_dir)) as session:
        return list(session.query(ConversationRow).all())


def test_a_walked_renewal_does_not_block_the_raise_talk(save_dir: Path) -> None:
    pid = _staff(save_dir)[0]
    turn = _state(save_dir).turn
    _renewal_due(save_dir, pid, raise_asked_turn=turn)
    with repository.open_session(_path(save_dir)) as session, session.begin():
        session.add(  # a renewal walked this month: cooling off for six months
            ConversationRow(
                kind="contract",
                deal_key=service.deal_key("contract", (OCCASIONS.index("renewal"), pid)),
                counterpart_key=f"person:{pid}",
                subject="Contract (renewal)",
                status="walked",
                opened_turn=turn,
                closed_turn=turn,
                cooldown_until=turn + 6,
                params={"occasion": "renewal", "person_id": pid},
                state={},
                suggestions=[],
                suggestions_source="templates",
                relationship_change=0,
                created_at=service._now(),
            )
        )
    person = _state(save_dir).person(pid)
    with _client(save_dir) as api:
        renewal = api.client.post(
            NEG, json={"kind": "contract", "params": {"occasion": "renewal", "person_id": pid}}
        )
        assert renewal.status_code == 400
        assert f"{person.first_name} {person.last_name} won't talk" in renewal.text
        raised = api.post(
            NEG, {"kind": "contract", "params": {"occasion": "raise", "person_id": pid}}
        )
        assert raised["status"] == "open"


def test_a_plain_raise_that_meets_the_request_answers_it(save_dir: Path) -> None:
    pid = _staff(save_dir)[0]
    _set_salary(save_dir, pid, 1_000_00)  # well under the market mid
    turn = _state(save_dir).turn
    _renewal_due(save_dir, pid, raise_asked_turn=turn)
    _mutate(  # a renewal not due: only the request
        save_dir,
        lambda s: put_record(s, replace(s.careers.record(pid), contract_until=s.turn + 12)),  # type: ignore[arg-type]
    )
    with _client(save_dir) as api:
        api.post(f"{BASE}/people/{pid}/raise", {"salary_cents": 1_001_00})
        record = _state(save_dir).careers.record(pid)
        assert record is not None and record.raise_asked_turn == turn  # not met: still open
        _set_energy(save_dir, 60)
        api.post(f"{BASE}/people/{pid}/raise", {"salary_cents": 100_000_000_00})
        record = _state(save_dir).careers.record(pid)
        assert record is not None and record.raise_asked_turn is None


# --- Ruling 6: Skip never cuts pay ------------------------------------------------------------


def test_a_renewals_skip_never_cuts_pay(save_dir: Path) -> None:
    pid = _staff(save_dir)[0]
    high = 2_000_000_00  # far above what the person would ask
    _set_salary(save_dir, pid, high)
    _renewal_due(save_dir, pid)
    with _client(save_dir) as api:
        talks = api.post(
            NEG, {"kind": "contract", "params": {"occasion": "renewal", "person_id": pid}}
        )
        api.post(f"{NEG}/{talks['negotiation_id']}/skip")
    e = _state(save_dir).employment_of(pid)
    assert e is not None and e.salary_cents >= high


# --- Item 31: crash and race tests for `contract` ---------------------------------------------


class Crash(Exception):
    """A process dying mid-request, as far as the save can tell."""


def _contract_until(save_dir: Path, pid: int) -> int | None:
    r = _state(save_dir).careers.record(pid)
    return None if r is None else r.contract_until


def _status(save_dir: Path, conv_id: int) -> str:
    with repository.open_session(_path(save_dir)) as session:
        row = session.get(ConversationRow, conv_id)
        assert row is not None
        return row.status


@pytest.mark.parametrize("boundary", ["after_the_action", "at_the_closure"])
@pytest.mark.parametrize("how", ["skip", "accept"])
def test_a_crash_inside_a_contracts_finish_leaves_it_open_and_unsigned(
    save_dir: Path,
    loaded: LoadedData,
    monkeypatch: pytest.MonkeyPatch,
    boundary: str,
    how: str,
) -> None:
    pid = _staff(save_dir)[0]
    _renewal_due(save_dir, pid)
    path = _path(save_dir)
    t = service.open_talks(path, loaded, "contract", {"occasion": "renewal", "person_id": pid})
    before = _contract_until(save_dir, pid)
    real_apply, real_close = repository.apply_in_session, service._close

    def apply_then_crash(*args: Any, **kwargs: Any) -> Any:
        real_apply(*args, **kwargs)
        raise Crash

    def crash_at_close(*args: Any, **kwargs: Any) -> None:
        real_close(*args, **kwargs)
        raise Crash

    if boundary == "after_the_action":
        monkeypatch.setattr(repository, "apply_in_session", apply_then_crash)
    else:
        monkeypatch.setattr(service, "_close", crash_at_close)
    with pytest.raises(Crash):
        getattr(service, how)(path, loaded, t.id)
    assert _status(save_dir, t.id) == "open" and _contract_until(save_dir, pid) == before
    monkeypatch.undo()
    done = getattr(service, how)(path, loaded, t.id)
    assert done.status in ("skipped", "agreed")
    signed = _contract_until(save_dir, pid)
    assert signed is not None and before is not None and signed > before
    with pytest.raises(NegotiationRuleError, match="over"):
        service.skip(path, loaded, t.id)
    assert _contract_until(save_dir, pid) == signed


@pytest.mark.parametrize("how", ["accept", "skip"])
def test_two_simultaneous_contract_finishes_sign_exactly_once(
    save_dir: Path, loaded: LoadedData, how: str
) -> None:
    from tst.sim.errors import SaveBusyError

    pid = _staff(save_dir)[0]
    _renewal_due(save_dir, pid)
    path = _path(save_dir)
    t = service.open_talks(path, loaded, "contract", {"occasion": "renewal", "person_id": pid})
    founder = _state(save_dir).founder_of(_state(save_dir).player.id)
    assert founder is not None
    energy = _state(save_dir).person_state(founder.id).energy
    start = threading.Barrier(2)
    results: list[str] = []

    def press() -> None:
        start.wait()
        try:
            getattr(service, how)(path, loaded, t.id)
            results.append("signed")
        except SaveBusyError:
            results.append("busy")
        except NegotiationRuleError:
            results.append("over")

    threads = [threading.Thread(target=press) for _ in range(2)]
    for th in threads:
        th.start()
    for th in threads:
        th.join(60)
    assert sorted(results) in (["busy", "signed"], ["over", "signed"]), results
    spent = _state(save_dir).person_state(founder.id).energy
    assert energy is not None and spent is not None
    with pytest.raises(NegotiationRuleError, match="over"):
        getattr(service, how)(path, loaded, t.id)
    # signed once: one agreement's energy at most, and the retry changed nothing
    assert _state(save_dir).person_state(founder.id).energy == spent
    need = contracts.agreement_energy(
        _state(save_dir), {"occasion": "renewal", "person_id": pid}, loaded.balance
    )
    assert 0 <= energy - spent <= need
