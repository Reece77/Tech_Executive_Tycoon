"""M55's API and hidden-value tests (docs/formulas.md 65; CLAUDE.md section 8). A stage-3 save in
January 2016 with cash and a video line: the media routes and their actions answer (sign a lead,
green-light a series with them, overrule them, refuse an ad tier before its month), and no
audience draw before release, no lead's ego or loyalty and no true creative or vision is served;
the event, LLM and conversation code never read them."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from tests.helpers import answer_events
from tests.integration.test_api_hiring import Client
from tst.api.app import create_app
from tst.config import Settings, get_settings
from tst.db.mappers import entry_to_row
from tst.db.repository import create_save, open_session
from tst.db.state_io import load_state, sync_state
from tst.loader import LoadedData
from tst.sim.calendar import ym_to_turn
from tst.sim.ledger import CASH, COMMON_EQUITY, LedgerEntry
from tst.sim.products.models import Product, ProductSegment
from tst.sim.state import with_company, with_product, with_segments

JAN_2016 = ym_to_turn(2016, 1)


def _save(tmp_path: Path, loaded: LoadedData) -> tuple[Path, int]:
    path = create_save(
        "nova", 6, "funded_spinout", company_name="Nova Co", data=loaded, save_dir=tmp_path
    )
    with open_session(path) as session:
        old = load_state(session)
        new = replace(old, turn=JAN_2016)
        new = with_company(new, replace(new.player, stage=3))
        pid, ids = new.next_ids.take("product")
        p = Product(
            id=pid,
            company_id=new.player.id,
            category="streaming",
            name="Nova Stream",
            status="live",
            quality=60.0,
            feature_points=40.0,
            brand=40.0,
            marketing_budget_cents=0,
            created_turn=new.turn,
            launched_turn=new.turn,
        )
        new = replace(with_product(new, p), next_ids=ids)
        new = with_segments(new, [ProductSegment(pid, "viewers", 900, 0.0)], [])
        sync_state(session, old, new)
        cash = LedgerEntry.transfer(
            turn=new.turn - 1,
            entity_id=new.player.id,
            memo="Test funding",
            debit=CASH,
            credit=COMMON_EQUITY,
            amount=100_000_000_000_00,
        )
        session.add(entry_to_row(cash))
        session.execute(text("UPDATE save_meta SET current_turn = :t"), {"t": JAN_2016})
        session.commit()
    return path, pid


def _keys(node: object, out: set[str]) -> set[str]:
    if isinstance(node, dict):
        for k, v in node.items():
            out.add(k)
            _keys(v, out)
    elif isinstance(node, list):
        for x in node:
            _keys(x, out)
    return out


def test_media_routes_actions_and_hidden_values(tmp_path: Path, loaded: LoadedData) -> None:
    saves = tmp_path / "saves"
    path, pid = _save(saves, loaded)
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(save_dir=saves)
    with TestClient(app) as c:
        api = Client(c)
        base = f"/api/saves/{path.name.removesuffix('.tst.sqlite')}"
        answer_events(path, loaded)
        api.post(f"{base}/advance")
        body = api.get(f"{base}/media")
        offers = body["studio"]["offers"]
        assert offers, "January's leads are on offer"
        o = offers[0]
        api.post(f"{base}/media/leads", {"year": o["year"], "n": o["n"], "years": 99}, 400)
        out = api.post(f"{base}/media/leads", {"year": o["year"], "n": o["n"], "years": 3})
        (lead,) = out["media"]["studio"]["leads"]
        series = next(k for k in out["media"]["studio"]["kinds"] if k["key"] == "series")
        green = {
            "name": "Harbour Lights",
            "kind": "series",
            "budget_cents": series["typical_budget_cents"],
            "lead_person_id": lead["person_id"],
            "window": "own",
            "service_product_id": pid,
        }
        api.post(f"{base}/media/titles", {**green, "budget_cents": 1}, 400)
        out = api.post(f"{base}/media/titles", green)
        (title,) = out["media"]["studio"]["slate"]
        assert title["audience"] is None and title["quality"] is None and title["expected"] is None
        out = api.post(f"{base}/media/titles/{title['id']}/overrule")
        inbox = api.get(f"{base}/inbox")
        assert any("Morale warning" in json.dumps(x) for x in inbox["items"]), "the warning"
        api.post(f"{base}/media/lines/{pid}", {"ad_tier": True}, 400)  # before November 2022
        months = series["dev_months"]
        texts = []
        for _ in range(months + 1):
            answer_events(path, loaded)
            api.post(f"{base}/advance")
            texts.append(json.dumps(api.get(f"{base}/media")))
        media = api.get(f"{base}/media")
        for t in media["studio"]["slate"]:  # M66: Studio's Revenue column, summed here
            assert t["total_revenue_cents"] == t["revenue_cents"] + t["attributed_cents"]
        explain = api.get(f"{base}/explain/title_result?entity={title['id']}")
        assert explain["value"] is not None and explain["items"]
        with open_session(path) as session:
            state = load_state(session)
    released = media["studio"]["released"]
    assert released and released[0]["audience"] is not None, "its audience at release"
    t = state.media.title(title["id"])
    assert t is not None and t.audience is not None
    # hidden values: no ego, loyalty, true creative or vision, nor an audience before release
    keys = set()
    for x in (body, out, media):
        _keys(x, keys)
    for word in ("ego", "loyalty", "creative_off", "vision_off", "draw", "morale_sum", "grievance"):
        assert word not in keys
    for x in state.media.leads:
        assert f"{x.ego}" not in "".join(texts)
        assert f"{x.loyalty}" not in "".join(texts)
        assert f"{x.creative}" not in "".join(texts)
    before = [s for s in texts if '"stage": "development"' in s and title["name"] in s]
    assert before
    from tst.api.schemas import media as schemas

    names: set[str] = set()
    for cls in vars(schemas).values():
        if isinstance(cls, type) and hasattr(cls, "model_fields"):
            names |= set(cls.model_fields)
    assert not names & {"ego", "loyalty", "creative_off", "vision_off", "draws", "grievance"}


def test_prompts_never_read_media_hidden_values() -> None:
    """The event, LLM and conversation code (ADR-0005) never read a lead's hidden traits, the
    audience draw or the media stream."""
    root = Path(__file__).resolve().parents[2] / "tst"
    for package in ("events", "llm", "conversations"):
        for source in (root / package).rglob("*.py"):
            code = source.read_text(encoding="utf-8")
            for name in ("media.leads", "talent.candidate", "draw_audience", "media.draws",
                         "tst.sim.media.draws", "creative_off", ".grievance"):  # fmt: skip
                assert name not in code, (source, name)


def test_paired_state_a_leads_true_values_change_nothing_shown(
    tmp_path: Path, loaded: LoadedData, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M57r-B (review 10 item 4, F3; ruling 2): two leads on offer with the same shown ranges
    and other true creative and vision (and ego and loyalty) give byte-identical media JSON,
    fee included: the fee is priced from the shown ranges' centres (it inverted to the true
    creative + vision to six decimals)."""
    from tst.sim.media import talent

    saves = tmp_path / "saves"
    path, _pid = _save(saves, loaded)
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(save_dir=saves)
    real = talent.candidate
    bodies = []
    with TestClient(app) as c:
        api = Client(c)
        base = f"/api/saves/{path.name.removesuffix('.tst.sqlite')}"
        answer_events(path, loaded)
        api.post(f"{base}/advance")
        for delta in (0.0, 0.4):

            def shifted(*args: object, _d: float = delta, **kwargs: object) -> talent.Candidate:
                c0 = real(*args, **kwargs)  # type: ignore[arg-type]
                hw = loaded.balance.media.talent.reveal_hw
                # the true value moves by _d and the offset back by _d / hw: the same centre
                return replace(
                    c0,
                    creative=c0.creative + _d,
                    vision=c0.vision + _d,
                    creative_off=c0.creative_off - _d / hw,
                    vision_off=c0.vision_off - _d / hw,
                    ego=c0.ego + 3 * _d,
                    loyalty=c0.loyalty - 3 * _d,
                )

            monkeypatch.setattr(talent, "candidate", shifted)
            bodies.append(json.dumps(api.get(f"{base}/media"), sort_keys=True))
    assert json.loads(bodies[0])["studio"]["offers"], "leads on offer"
    assert bodies[0] == bodies[1]


def test_a_leads_fee_is_a_round_figure_from_the_shown_centres(loaded: LoadedData) -> None:
    from tst.sim.media import talent

    b = loaded.balance
    person = None  # the fee reads no person
    for creative, vision, c_off, v_off in ((12.3, 15.1, 0.2, -0.4), (9.0, 18.0, -0.9, 0.9)):
        c = talent.Candidate(person, creative, vision, 10.0, 10.0, c_off, v_off)  # type: ignore[arg-type]
        lo_c, hi_c = talent.shown_range(creative, c_off, 0, b)
        lo_v, hi_v = talent.shown_range(vision, v_off, 0, b)
        exact = talent.fee_cents((lo_c + hi_c) / 2, (lo_v + hi_v) / 2, 0.0, b)
        fee = talent.offer_fee_cents(c, b)
        assert abs(fee - exact) <= exact * talent.FEE_STEP
        digits = str(fee).rstrip("0")
        assert len(digits) <= 2 or digits[-1] in "125"  # 1, 2 or 5 x a power of ten steps


def test_signing_reads_the_shown_fee_in_the_check_the_refusal_and_the_inbox(
    tmp_path: Path, loaded: LoadedData, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M67r-B (review 11 item 6, F04): SignLead checked cash against the fee from the true
    creative and vision and printed it in the refusal ("needs 24828756 cents" against
    26412477) and the inbox. Two leads with the same shown ranges now give the same refusal,
    the same inbox line, and the fee the contract posts."""
    from tst.sim.actions import apply_action
    from tst.sim.errors import SimError
    from tst.sim.media import talent
    from tst.sim.media.actions import SignLead
    from tst.sim.rng import RngFactory

    saves = tmp_path / "saves"
    path, _pid = _save(saves, loaded)
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(save_dir=saves)
    with TestClient(app) as c:
        answer_events(path, loaded)
        Client(c).post(f"/api/saves/{path.name.removesuffix('.tst.sqlite')}/advance")
    with open_session(path) as session:
        state = load_state(session)
    offer = next(o for o in state.media.offers if o.status == "open")
    founder = state.founder_of(state.player.id)
    assert founder is not None
    action = SignLead(founder.id, offer.year, offer.n, 2)
    real = talent.candidate
    b, d = loaded.balance, loaded.game_data
    seen = []
    for delta in (0.0, 0.4):

        def shifted(*args: object, _d: float = delta, **kwargs: object) -> talent.Candidate:
            c0 = real(*args, **kwargs)  # type: ignore[arg-type]
            hw = b.media.talent.reveal_hw
            return replace(
                c0,
                creative=c0.creative + _d,
                vision=c0.vision + _d,
                creative_off=c0.creative_off - _d / hw,
                vision_off=c0.vision_off - _d / hw,
            )

        monkeypatch.setattr(talent, "candidate", shifted)
        rng = RngFactory(state.save_meta.master_seed)
        poor = {(state.player.id, "1000_cash", "USD"): 1}
        with pytest.raises(SimError) as refused:
            apply_action(state, action, rng, b, d, poor, seq=1)  # type: ignore[arg-type]
        rich = {(state.player.id, "1000_cash", "USD"): 10**15}
        out = apply_action(state, action, rng, b, d, rich, seq=1)  # type: ignore[arg-type]
        lines = [(i.template, i.params) for i in out.log_items]
        seen.append((str(refused.value), lines))
    assert seen[0] == seen[1]
    assert any(t == "media_lead_signed" for t, _ in seen[0][1])
