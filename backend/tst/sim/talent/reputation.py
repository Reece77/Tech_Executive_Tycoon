"""Employer reputation (docs/formulas.md 69.4, M70): per company and region, 0-100.

Stored once the company has a talent record (69.8). Each month, in every region where the
company has staff or an assignment, it reverts toward 50 and moves with the month's events
among the company's people there: promotions, own graduates who grew, layoffs, resignations
and broken promises."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
from typing import Final

from tst.sim.data_models import Balance, GameData
from tst.sim.people.models import role_ability
from tst.sim.state import GameState
from tst.sim.talent import scouts as sc
from tst.sim.talent.models import Graduate, Reputation, TalentState

YEAR: Final = 12  # tunable-exempt: months in a year
PROMOTED: Final = "promoted"  # reason key (people/reasons.py) of a promotion
BROKEN: Final = "promise_broken"  # reason key of a broken promise (68.5)


def companies_with_records(t: TalentState) -> set[int]:
    ids: set[int] = {a.company_id for a in t.assignments}
    for coll in (t.pool, t.partnerships, t.interns, t.places, t.graduates, t.courses, t.budgets):
        ids.update(x.company_id for x in coll)
    ids.update(r.company_id for r in t.reputation)
    return ids


def word(value: float, balance: Balance) -> str:
    out = balance.talent.reputation.words[0].word
    for w in balance.talent.reputation.words:
        if value >= w.at:
            out = w.word
    return out


def _graduates(state: GameState, data: GameData) -> tuple[GameState, list[Graduate]]:
    """Each graduate's yearly mark: did their CA rise over the year?"""
    out = []
    changed = False
    for g in state.talent.graduates:
        if state.turn - g.mark_turn >= YEAR:
            person = state.person(g.person_id)
            e = state.employment_of(g.person_id)
            role = data.role(e.role if e is not None else person.role or "")
            ca = role_ability(person.skills, role)
            g = replace(g, ca_mark=ca, mark_turn=state.turn, growing=ca > g.ca_mark)
            changed = True
        out.append(g)
    if changed:
        state = sc.with_talent(state, replace(state.talent, graduates=tuple(out)))
    return state, out


def reputation_month(state: GameState, balance: Balance, data: GameData) -> GameState:
    t = state.talent
    companies = companies_with_records(t)
    if not companies:
        return state
    rb = balance.talent.reputation
    state, graduates = _graduates(state, data)
    events: dict[tuple[int, str], float] = defaultdict(float)
    regions: set[tuple[int, str]] = {(a.company_id, a.region) for a in t.assignments}
    for cid in sorted(companies):
        for e in state.staff(cid):
            regions.add((cid, state.person(e.person_id).region))
    for e in state.employments:
        if e.company_id not in companies or e.end_turn != state.turn or e.status != "ended":
            continue
        region = state.person(e.person_id).region
        if e.end_reason == "fired":
            events[(e.company_id, region)] -= rb.layoff
        elif e.end_reason in ("resigned", "poached"):
            events[(e.company_id, region)] -= rb.resignation
    for log in state.careers.reasons:
        job = state.employment_of(log.person_id)
        if job is None or job.company_id not in companies:
            continue
        cid, region = job.company_id, state.person(log.person_id).region
        for entry in log.entries:
            if entry.turn != state.turn:
                continue
            if entry.key == PROMOTED:
                events[(cid, region)] += rb.promotion
            elif entry.key == BROKEN:
                events[(cid, region)] -= rb.broken_promise
    for g in graduates:
        if g.growing:
            events[(g.company_id, state.person(g.person_id).region)] += rb.graduate_growth
    values = {(r.company_id, r.region): r.value for r in t.reputation}
    for key in sorted(regions | set(events)):
        r = values.get(key, rb.start)
        # money-exact: ratio (reputation points, 0-100, not money)
        values[key] = min(100.0, max(0.0, r + rb.revert * (sc.REP_MID - r) + events.get(key, 0.0)))
    reputation = tuple(Reputation(c, reg, v) for (c, reg), v in sorted(values.items()))
    return sc.with_talent(state, replace(state.talent, reputation=reputation))
