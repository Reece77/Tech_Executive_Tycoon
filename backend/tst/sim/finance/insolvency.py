"""Insolvency, bridges and bankruptcy (docs/formulas.md 14.7, ADR-0018), and stages from
funding (14.8).

Phase 7, after the month's costs: an accepted bridge posts; an offer past its last turn
lapses; then if cash is below zero the company is insolvent (a critical note), existing
investors may offer one bridge per insolvency, and the third consecutive month ends the game.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace

from simcore.kernel.money import Cents, times

from tst.sim.calendar import format_turn
from tst.sim.data_models import SERIES, Balance, GameData
from tst.sim.finance.board import average_confidence
from tst.sim.finance.captable import closed_rounds, last_round
from tst.sim.finance.fundraising import FINANCE_LINK, safe_entries
from tst.sim.finance.models import SERIES_LABELS, Safe
from tst.sim.finance.statements import projected_net_burn
from tst.sim.hiring.models import Candidate
from tst.sim.ledger import CASH, AccountCode, CurrencyCode, LedgerEntry, account_balance
from tst.sim.log import LogItem, inbox_item
from tst.sim.rivals.models import FreeAgent
from tst.sim.state import (
    CompanyState,
    GameState,
    reach_stage,
    with_candidate,
    with_company,
    with_employment,
    with_free_agent,
    with_pool,
    with_product,
    with_product_segment,
    with_safe,
)

STAGE_LABELS = {2: "venture-backed", 3: "scale-up"}  # tunable-exempt: spec section 3 names


def post_bridges(
    state: GameState, balance: Balance
) -> tuple[GameState, tuple[LedgerEntry, ...], tuple[LogItem, ...]]:
    """Accepted bridges' money arrives; offers past their last turn lapse."""
    entries: list[LedgerEntry] = []
    logs: list[LogItem] = []
    for safe in state.safes:
        if safe.kind != "bridge":
            continue
        params = {"amount_cents": safe.amount_cents, "cap_cents": safe.cap_cents}
        if safe.status == "accepted":
            safe = replace(safe, status="outstanding", resolved_turn=state.turn)
            state = with_safe(state, safe)
            entries += safe_entries(state, safe, balance, "Bridge SAFE")
            logs.append(
                inbox_item(
                    state.turn, safe.company_id, "bridge_funded", link_kind=FINANCE_LINK, **params
                )
            )
        elif (
            safe.status == "offered"
            and (safe.expires_turn if safe.expires_turn is not None else 0) < state.turn
        ):
            state = with_safe(state, replace(safe, status="lapsed", resolved_turn=state.turn))
            logs.append(
                inbox_item(
                    state.turn, safe.company_id, "bridge_lapsed", link_kind=FINANCE_LINK, **params
                )
            )
    return state, tuple(entries), tuple(logs)


def bridge_amount(
    state: GameState, company_id: int, cash: Cents, balance: Balance, data: GameData
) -> Cents:
    """M4b (14.7): burn_months x this month's projected net burn, plus whatever gets cash back
    to zero. Computed when the bridge is accepted, so one taken in the last month of grace
    still clears the deficit; an offer shows what it would be today."""
    burn = projected_net_burn(state, company_id, balance, data)
    return round(balance.bankruptcy.bridge_burn_months * max(burn, 0)) + max(0, -cash)


def small_startups(state: GameState, balance: Balance) -> tuple[GameState, list[CompanyState]]:
    """M15a (30.7 V5, product manager 2026-11-07): each rival startup below
    rivals.startup.small_staff people counts its consecutive small month ends; at
    rivals.startup.small_months it is due to close (shut down or acqui-hired)."""
    sb = balance.rivals.startup
    due: list[CompanyState] = []
    for company in state.companies:
        if not company.is_startup or not company.alive or company.is_player:
            continue
        small = len(state.staff(company.id)) < sb.small_staff
        since = company.small_since_turn
        if not small:
            if since is not None:
                state = with_company(state, replace(company, small_since_turn=None))
            continue
        if since is None:
            state = with_company(state, replace(company, small_since_turn=state.turn))
            since = state.turn
        if state.turn - since + 1 >= sb.small_months:
            due.append(state.company(company.id))
    return state, due


def insolvency(
    state: GameState,
    balances: Mapping[tuple[int, AccountCode, CurrencyCode], Cents],
    balance: Balance,
    data: GameData,
) -> tuple[GameState, tuple[LogItem, ...]]:
    """Cash below zero at the end of phase 7: insolvency notes, a bridge offer, bankruptcy."""
    bk = balance.bankruptcy
    logs: list[LogItem] = []
    state, small = small_startups(state, balance)
    for company in small:  # closed before the cash test: History says why (record_failures)
        state, failed = fail_rival(
            state, company, balance.hiring.candidate_shelf_turns, balance.rivals.free_agent_months
        )
        logs += failed
    for company in state.ledger_companies():
        cash = account_balance(balances, company.id, CASH)
        parent = company.parent_id
        covered = parent is not None and account_balance(balances, parent, CASH) >= -cash
        if cash >= 0 or covered:  # a kept brand never fails while its parent can pay (28.5)
            if company.insolvent_months:
                state = with_company(state, replace(company, insolvent_months=0))
            continue
        if not company.is_player:
            from tst.sim.vehicles.rivals import holds

            if holds(state, company, balance, data):  # M38 (49.1): car makers follow history
                continue
            from tst.sim.robotics.rivals import holds as robot_holds

            if robot_holds(state, company, balance, data):  # M39 (53.1): robot makers likewise
                continue
            from tst.sim.pharma.rivals import holds as pharma_holds

            if pharma_holds(state, company, balance, data):  # M42 (55.5): drug makers likewise
                continue
            from tst.sim.space.rivals import holds as space_holds

            if space_holds(state, company, balance, data):  # M40 (56): space companies likewise
                continue
            from tst.sim.telecom.rivals import holds as telecom_holds

            if telecom_holds(state, company, balance, data):  # M53 (62.4): operators likewise
                continue
            from tst.sim.finserv.rivals import holds as finance_holds

            if finance_holds(state, company, balance, data):  # M54 (64.5): finance likewise
                continue
            from tst.sim.media.rivals import holds as media_holds

            if media_holds(state, company, balance, data):  # M55 (65.7): media rivals likewise
                continue
        months = company.insolvent_months + 1
        state = with_company(state, replace(company, insolvent_months=months))
        if not company.is_player:  # a rival fails after the same months; no bridges (15.1)
            if months >= bk.months:
                state, failed = fail_rival(
                    state,
                    state.company(company.id),
                    balance.hiring.candidate_shelf_turns,
                    balance.rivals.free_agent_months,
                )
                logs += failed
            continue
        logs.append(
            inbox_item(
                state.turn,
                company.id,
                "insolvent",
                link_kind=FINANCE_LINK,
                cash_cents=cash,
                needed_cents=-cash,
                month=months,
            )
        )
        if months >= bk.months:
            state = replace(
                state,
                save_meta=replace(state.save_meta, game_state="bankrupt", ended_turn=state.turn),
            )
            logs.append(inbox_item(state.turn, company.id, "bankrupt", months=bk.months))
            continue
        avg = average_confidence(state, company.id)
        latest = last_round(state, company.id)
        since = state.turn - months + 1  # the turn this insolvency began
        offered = any(
            s.kind == "bridge" and s.raised_turn >= since for s in state.company_safes(company.id)
        )
        post = latest.post_money_cents if latest is not None else None
        if avg is None or avg < bk.bridge_min_confidence or offered or post is None:
            continue
        amount = bridge_amount(state, company.id, cash, balance, data)
        cap = times(post, bk.bridge_cap_of_post)
        safe_id, ids = state.next_ids.take("safe")
        expires = state.turn + bk.bridge_open_turns
        state = with_safe(
            replace(state, next_ids=ids),
            Safe(
                id=safe_id,
                company_id=company.id,
                kind="bridge",
                amount_cents=amount,
                cap_cents=cap,
                status="offered",
                raised_turn=state.turn,
                expires_turn=expires,
            ),
        )
        logs.append(
            inbox_item(
                state.turn,
                company.id,
                "bridge_offered",
                link_kind=FINANCE_LINK,
                link_id=safe_id,
                amount_cents=amount,
                cap_cents=cap,
                deadline=format_turn(expires),
            )
        )
    return state, tuple(logs)


def funding_stages(state: GameState, balance: Balance) -> tuple[GameState, tuple[LogItem, ...]]:
    """Phase 10 (14.8): from stage 1, a closed seed reaches stage 2 and a closed Series B
    stage 3, as ARR does (11.11). Stages only rise."""
    logs: list[LogItem] = []
    for company in state.ledger_companies():
        if company.stage < 1:
            continue
        done = {r.series for r in closed_rounds(state, company.id)}
        stage = company.stage
        reached = None
        for gate, series in sorted(balance.stages.funding.items()):
            later = SERIES[SERIES.index(series) :]
            if stage < gate and any(s in done for s in later):
                stage, reached = gate, series
        if reached is None:
            continue
        state = with_company(state, reach_stage(company, stage, state.turn))
        logs.append(
            inbox_item(
                state.turn,
                company.id,
                "stage_from_funding",
                stage_label=STAGE_LABELS.get(stage, f"stage {stage}"),
                series=SERIES_LABELS[reached],
                company=company.name,
            )
        )
    return state, tuple(logs)


def fail_rival(
    state: GameState, company: CompanyState, shelf_turns: int, free_agent_months: int
) -> tuple[GameState, list[LogItem]]:
    """A rival bankrupt for bankruptcy.months month ends (15.1): its products retire and their
    customers return to the unserved pool, its staff are released, its pools empty. Released
    people join the player's open search for their role, or else the free-agent pool for the
    player's later searches (M6 sub-task 0)."""
    state = with_company(state, replace(company, failed_turn=state.turn))
    for product in state.company_products(company.id):
        if product.status == "retired":
            continue
        for seg in state.segments_of(product.id):
            state = with_product_segment(state, replace(seg, customers=0.0))
        state = with_product(state, replace(product, status="retired", retired_turn=state.turn))
    player_searches = {
        search.role: search
        for search in sorted(state.open_searches(state.player.id), key=lambda x: -x.id)
    }
    for e in state.staff(company.id):
        state = with_employment(
            state, replace(e, status="ended", end_turn=state.turn, end_reason="company_failed")
        )
        # A failed rival's people join the player's open search for their role (15.4).
        search = player_searches.get(e.role)
        if search is not None and state.candidate(e.person_id) is None:
            state = with_candidate(
                state,
                Candidate(
                    person_id=e.person_id,
                    company_id=state.player.id,
                    search_id=search.id,
                    channel=search.channel,
                    created_turn=state.turn,
                    expires_turn=state.turn + shelf_turns,
                ),
            )
        elif search is None:
            state = with_free_agent(
                state,
                FreeAgent(e.person_id, e.role, state.turn, state.turn + free_agent_months),
            )
    for pool in state.company_pools(company.id):
        state = with_pool(state, replace(pool, headcount=0.0))
    return state, [inbox_item(state.turn, company.id, "rival_failed", company=company.name)]
