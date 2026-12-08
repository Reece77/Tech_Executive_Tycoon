"""Phase 8's careers step (docs/formulas.md 68.1, 68.3, M63), before morale: each of the player's
people gets a career record (their ambitions drawn on first need), promotions and launches are
noted, a passed-over unit-mate with title among their ambitions loses morale, the year's CA mark
moves, and people with money among their ambitions may ask for a raise. Records of people who
left are dropped."""

from __future__ import annotations

from dataclasses import replace

from tst.sim.data_models import Balance, GameData
from tst.sim.log import LogItem, inbox_item
from tst.sim.people.ambitions import (
    DECISION_FAMILY,
    REQUEST_KIND,
    YEAR,
    career_gen,
    draw_ambitions,
)
from tst.sim.people.careers import CareerRecord
from tst.sim.people.models import Employment, current_ability
from tst.sim.people.reasons import add_reasons, drop_people
from tst.sim.rng import RngFactory
from tst.sim.scale import clamp_morale
from tst.sim.state import GameState, with_person_state

LADDER = ("junior", "mid", "senior", "staff", "principal")  # 13.8's promotion ladder


def _rank(level: str) -> int:
    return LADDER.index(level) if level in LADDER else -1


def player_staff(state: GameState) -> list[Employment]:
    """The player's companies' non-founder staff (active or on notice), by person id."""
    out = []
    for company in state.companies:
        if not company.is_player:
            continue
        founder = state.founder_of(company.id)
        out += [e for e in state.staff(company.id) if founder is None or e.person_id != founder.id]
    return sorted(out, key=lambda e: e.person_id)


def _launched(state: GameState, company_id: int) -> set[int | None]:
    """Units (None: the root) working on a product that went live this month."""
    out: set[int | None] = set()
    company = state.company(company_id)
    for product in state.company_products(company_id):
        if product.launched_turn != state.turn:
            continue
        if company.root_product_id == product.id:
            out.add(None)
        out.update(u.id for u in state.active_units(company_id) if u.product_id == product.id)
    return out


def careers_month(
    state: GameState, rng: RngFactory, balance: Balance, data: GameData
) -> tuple[GameState, tuple[LogItem, ...]]:
    cfg = balance.careers
    logs: list[LogItem] = []
    reasons: list[tuple[int, str, float]] = []
    staff = player_staff(state)
    launched = {cid: _launched(state, cid) for cid in {e.company_id for e in staff}}
    records: dict[int, CareerRecord] = {r.person_id: r for r in state.careers.records}
    promoted: list[tuple[Employment, str]] = []  # (employment, level before)
    morale: dict[int, float] = {}
    for e in staff:
        person = state.person(e.person_id)
        r = records.get(e.person_id)
        if r is None:
            ca = current_ability(person, data)
            r = CareerRecord(
                person_id=person.id,
                company_id=e.company_id,
                ambitions=draw_ambitions(person, person.age(state.turn), rng, cfg.ambitions),
                drawn_turn=state.turn,
                level=e.level,
                level_since=e.start_turn,
                ca_mark=ca,
                mark_turn=state.turn,
                joined_turn=e.start_turn,
            )
        if r.company_id != e.company_id:
            r = replace(r, company_id=e.company_id)
        if e.level != r.level:
            if _rank(e.level) > _rank(r.level):
                promoted.append((e, r.level))
                reasons.append((person.id, "promoted", 0.0))
            r = replace(r, level=e.level, level_since=state.turn)
        if state.turn - r.mark_turn >= YEAR:
            r = replace(r, ca_mark=current_ability(person, data), mark_turn=state.turn)
        if e.unit_id in launched.get(e.company_id, set()):
            r = replace(r, last_launch_turn=state.turn)
        r, made, lapsed = _raise_request(state, r, e, rng, balance, data)
        if made:
            logs.append(made)
        if lapsed:
            morale[person.id] = morale.get(person.id, 0.0) - cfg.raise_request.ignored
            reasons.append((person.id, "raise_ignored", -cfg.raise_request.ignored))
        records[person.id] = r
    # passed over (68.3): a unit-mate in the same role at the promoted person's old level
    by_unit: dict[tuple[int, int | None], list[Employment]] = {}
    for e in staff:
        by_unit.setdefault((e.company_id, e.unit_id), []).append(e)
    for e, before in promoted:
        for mate in by_unit.get((e.company_id, e.unit_id), []):
            r = records[mate.person_id]
            if (
                mate.person_id == e.person_id
                or mate.status != "active"
                or mate.role != e.role
                or mate.level != before
                or "title" not in r.ambitions
            ):
                continue
            morale[mate.person_id] = morale.get(mate.person_id, 0.0) - cfg.passed_over
            reasons.append((mate.person_id, "passed_over", -cfg.passed_over))
    keep = {e.person_id for e in staff}
    careers = replace(
        state.careers, records=tuple(records[k] for k in sorted(records) if k in keep)
    )
    state = drop_people(state.evolve(careers=careers), keep)
    for pid, delta in sorted(morale.items()):
        ps = state.person_state(pid)
        if ps.morale is not None:
            state = with_person_state(state, replace(ps, morale=clamp_morale(ps.morale + delta)))
    state = add_reasons(state, reasons, balance)
    return state, tuple(logs)


def raise_satisfied(state: GameState, e: Employment, balance: Balance, data: GameData) -> bool:
    """68.3: pay no longer below raise_request.below x the market mid (the request's cause)."""
    from tst.sim.org.morale import market_mid_for

    below = balance.careers.raise_request.below
    mid = market_mid_for(state, e, balance, data)
    return not mid or e.salary_cents >= mid * below  # money-exact: comparison


def answer_raise_request(
    state: GameState, person_id: int, balance: Balance, data: GameData
) -> GameState:
    """M67r-B (item 18): an open raise request is answered by a raise that meets it, with no
    lapse (an ordinary raise, not only the contract talk)."""
    from tst.sim.people.ambitions import put_record

    record = state.careers.record(person_id)
    e = state.employment_of(person_id)
    if record is None or record.raise_asked_turn is None or e is None:
        return state
    if not raise_satisfied(state, e, balance, data):
        return state
    return put_record(state, replace(record, raise_asked_turn=None))


def _raise_request(
    state: GameState,
    r: CareerRecord,
    e: Employment,
    rng: RngFactory,
    balance: Balance,
    data: GameData,
) -> tuple[CareerRecord, LogItem | None, bool]:
    """68.3: a request made this month (an inbox item), or an open one that lapsed."""
    rq = balance.careers.raise_request
    if r.raise_asked_turn is not None:
        if state.turn - r.raise_asked_turn >= rq.wait_months:
            return replace(r, raise_asked_turn=None), None, True
        return r, None, False
    if "money" not in r.ambitions or e.status != "active":
        return r, None, False
    if r.last_request_turn is not None and state.turn - r.last_request_turn < rq.every_months:
        return r, None, False
    if raise_satisfied(state, e, balance, data):
        return r, None, False
    gen = career_gen(rng, state.turn, DECISION_FAMILY, r.person_id, state.turn, REQUEST_KIND)
    if float(gen.random()) >= rq.chance:
        return r, None, False
    person = state.person(r.person_id)
    note = inbox_item(
        state.turn,
        e.company_id,
        "raise_request",
        link_kind="person",
        link_id=person.id,
        name=f"{person.first_name} {person.last_name}",
        months=rq.wait_months,
    )
    return replace(r, raise_asked_turn=state.turn, last_request_turn=state.turn), note, False
