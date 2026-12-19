"""The scouting month (docs/formulas.md 69.2-69.3, M70): assignments that lapse, travel costs,
finds, watching, and pool entries that leave."""

from __future__ import annotations

from dataclasses import replace

from tst.sim.data_models import Balance, GameData
from tst.sim.ledger import CASH, RECRUITING, LedgerEntry, ledger_line
from tst.sim.log import LogItem, inbox_item
from tst.sim.rng import RngFactory
from tst.sim.state import GameState
from tst.sim.talent import scouts as sc
from tst.sim.talent.models import Report

TRAVEL_MEMO = "Scouts' travel"


def drop_people(state: GameState, ids: set[int]) -> GameState:
    """Generated people who leave the pipeline leave the game (69.2): anyone in `ids` who has
    no employment, candidacy or other pipeline record, with their knowledge and reports."""
    if not ids:
        return state
    keep = state.talent.people() | {c.person_id for c in state.candidates}
    gone = {
        pid
        for pid in ids
        if pid not in keep
        and state.employment_of(pid) is None
        and not any(e.person_id == pid for e in state.employments)
        and not any(a.person_id == pid for a in state.free_agents)
    }
    if not gone:
        return state
    t = state.talent
    reports = tuple(r for r in t.reports if r.person_id not in gone)
    state = state.evolve(
        people=tuple(p for p in state.people if p.id not in gone),
        reveals=tuple(r for r in state.reveals if r.person_id not in gone),
        person_states=tuple(p for p in state.person_states if p.person_id not in gone),
    )
    return sc.with_talent(state, replace(t, reports=reports))


def lapse_assignments(state: GameState) -> GameState:
    """An assignment ends when the scout leaves or changes role; their watching with it."""
    t = state.talent
    kept = []
    for a in t.assignments:
        e = state.employment_of(a.scout_id)
        if (
            e is not None
            and e.status == "active"
            and e.company_id == a.company_id
            and e.role == sc.SCOUT_ROLE
        ):
            kept.append(a)
    if len(kept) == len(t.assignments):
        return state
    scouts = {a.scout_id for a in kept}
    pool = tuple(
        replace(e, watcher_id=None) if e.watcher_id not in (None, *scouts) else e for e in t.pool
    )
    return sc.with_talent(state, replace(t, assignments=tuple(kept), pool=pool))


def travel(state: GameState, balance: Balance) -> tuple[LedgerEntry, ...]:
    """69.1: each assigned scout's travel this month, one entry a company."""
    by_company: dict[int, int] = {}
    for a in state.talent.assignments:
        cents = balance.talent.scout.travel_cents[a.region]
        by_company[a.company_id] = by_company.get(a.company_id, 0) + cents
    return tuple(
        LedgerEntry(
            state.turn,
            cid,
            TRAVEL_MEMO,
            (ledger_line(RECRUITING, cents), ledger_line(CASH, -cents)),
        )
        for cid, cents in sorted(by_company.items())
        if cents
    )


def leave_pool(state: GameState, balance: Balance) -> GameState:
    """Entries leave (69.2): hired by the company, gone from the game, or listed too long."""
    t = state.talent
    months = balance.talent.pool.listed_months
    kept, left = [], set()
    known = {p.id for p in state.people}
    for e in t.pool:
        employment = state.employment_of(e.person_id)
        hired = employment is not None and employment.company_id == e.company_id
        stale = not e.shortlisted and state.turn - e.found_turn >= months
        candidate = state.candidate(e.person_id)
        pending = candidate is not None and candidate.company_id == e.company_id
        if e.person_id not in known or hired or (stale and not pending):
            left.add(e.person_id)
            continue
        kept.append(e)
    if not left:
        return state
    still = {k.person_id for k in kept}
    reports = tuple(r for r in t.reports if r.person_id in still)
    state = sc.with_talent(state, replace(t, pool=tuple(kept), reports=reports))
    return drop_people(state, left)


def watching(state: GameState, rng: RngFactory, balance: Balance, data: GameData) -> GameState:
    """Each watched person's report narrows a month (69.3); the first month makes it."""
    t = state.talent
    reports = {(r.scout_id, r.person_id): r for r in t.reports}
    changed = False
    for e in t.pool:
        if e.watcher_id is None:
            continue
        a = t.assignment(e.watcher_id)
        if a is None:
            continue
        scout = state.person(e.watcher_id)
        person = state.person(e.person_id)
        key = (scout.id, person.id)
        report: Report = reports.get(key) or sc.new_report(
            state, rng, scout, person, e.company_id, balance, data
        )
        judgement = scout.skills[sc.JUDGEMENT]
        reports[key] = sc.watch_month(report, judgement, a.specialism, state.turn, balance, data)
        changed = True
    if not changed:
        return state
    return sc.with_talent(state, replace(t, reports=sc.sorted_reports(list(reports.values()))))


def scouting_month(
    state: GameState, rng: RngFactory, balance: Balance, data: GameData
) -> tuple[GameState, tuple[LedgerEntry, ...], tuple[LogItem, ...]]:
    """69.2-69.3 for every company with scouts or a pool."""
    state = lapse_assignments(state)
    state = leave_pool(state, balance)
    entries = travel(state, balance)
    logs: list[LogItem] = []
    found_by: dict[int, int] = {}
    for a in state.talent.assignments:
        state, n = sc.scout_finds(state, a, rng, balance, data)
        found_by[a.company_id] = found_by.get(a.company_id, 0) + n
    for cid, n in sorted(found_by.items()):
        if n:
            logs.append(inbox_item(state.turn, cid, "scouts_found", link_kind="shortlist", count=n))
    state = watching(state, rng, balance, data)
    return state, entries, tuple(logs)
