"""M71 sub-task 1 (playtest 7, P1): nothing lapses unseen.

The 1995 garage went bankrupt after a bridge "lapsed without an answer": it never reached
Needs you or What next, and Continue said nothing. This replays it on the practice save's
start (the garage in January 1995, seed 1995): a bridge offered by the investors one month,
then Continue pressed twice without opening the inbox. Every offer with an expiry is now in
Needs you from the month it arrives, What next names its deadline, the events route lists
it, Until needed stops for it, and in its last month it is flagged as lapsing at Continue.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import text

from tests.integration.test_api_hiring import Client
from tst.api.app import create_app
from tst.config import Settings, get_settings
from tst.db.models import InboxItemRow
from tst.db.repository import create_save, open_session
from tst.db.state_io import load_state, sync_state
from tst.loader import LoadedData
from tst.sim.calendar import format_turn
from tst.sim.finance.models import Safe
from tst.sim.offers import lapsing, open_offers
from tst.sim.state import with_safe

BRIDGE_ID = 1


def _garage_with_a_bridge(save_dir: Path, loaded: LoadedData) -> Path:
    """The practice save `pt-1995` (tools/e2e_m50c_save.py), one month in, with a bridge its
    investors offered last month (as `insolvency.offer_bridges` writes it, 14.7)."""
    path = create_save(
        "garage",
        1995,
        "garage_bootstrap",
        company_name="Dialtone Web Works",
        data=loaded,
        save_dir=save_dir,
        start_year=1995,
    )
    with open_session(path) as session:
        old = load_state(session)
        turn = old.turn + 1
        offered = turn - 1
        new = with_safe(
            replace(old, turn=turn),
            Safe(
                id=BRIDGE_ID,
                company_id=old.player.id,
                kind="bridge",
                amount_cents=25_000_000,
                cap_cents=200_000_000,
                status="offered",
                raised_turn=offered,
                expires_turn=offered + loaded.balance.bankruptcy.bridge_open_turns,
            ),
        )
        sync_state(session, old, new)
        session.execute(text("UPDATE save_meta SET current_turn = :t"), {"t": turn})
        session.add(
            InboxItemRow(
                turn=offered,
                company_id=old.player.id,
                template="bridge_offered",
                title="Your investors offer a bridge",
                body="Accept by the deadline.",
                link_kind="finance",
                link_id=BRIDGE_ID,
                read=False,
                archived=False,
                bookmarked=False,
            )
        )
        session.commit()
    return path


def test_the_garage_bridge_reaches_needs_you_and_continue_warns(
    tmp_path: Path, loaded: LoadedData
) -> None:
    saves = tmp_path / "saves"
    path = _garage_with_a_bridge(saves, loaded)
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(save_dir=saves)
    with TestClient(app) as c:
        api = Client(c)
        base = f"/api/saves/{path.name.removesuffix('.tst.sqlite')}"
        with open_session(path) as session:
            state = load_state(session)
        (offer,) = open_offers(state, loaded.balance)
        assert offer.kind == "bridge" and offer.last_turn is not None
        # Needs you holds the bridge from the month it arrived (P1: it never did)
        needs = api.get(f"{base}/inbox?needs_you=true")
        assert [i["kind"] for i in needs["items"]] == ["bridge_offered"]
        # What next names it with its deadline
        items = api.get(f"{base}/what-next")["items"]
        assert items[0]["key"] == "offer"
        assert f"answer by {format_turn(offer.last_turn)}" in items[0]["text"]
        # Until needed stops at once: an offer waits that arrived before it was pressed only
        # if it lapses now, so play to its last month first
        events = api.get(f"{base}/events")
        assert [(o["kind"], o["lapses_now"]) for o in events["offers"]] == [("bridge", False)]
        while api.get(f"{base}/events")["offers"][0]["lapses_now"] is False:
            api.post(f"{base}/advance")  # the first press of Continue
        with open_session(path) as session:
            state = load_state(session)
        assert state.turn == offer.last_turn and lapsing(state, loaded.balance)
        events = api.get(f"{base}/events")
        assert events["offers"][0]["deadline_label"] == "it lapses when you press Continue"
        assert api.get(f"{base}/inbox?needs_you=true")["items"][0]["kind"] == ("bridge_offered")
        stop = api.post(f"{base}/continue-until")
        assert (stop["months_played"], stop["stopped_for"]) == (0, "offer")
        # the second press: the player chose to let it lapse, warned (the front end asks)
        api.post(f"{base}/advance")
        assert api.get(f"{base}/events")["offers"] == []
        assert api.get(f"{base}/inbox?needs_you=true")["items"] == []
