"""Training (docs/formulas.md 69.7, M70): courses, a unit's training budget spent by the hiring
area's owner, and the training centre.

A course raises a person's role skills in one family toward their potential: `gain / months x
room` a month, `room = clamp((PA - CA) / room_span, 0, 1)`. While on it they give up
`time_share` of their output. Nothing here draws: training is deterministic."""

from __future__ import annotations

from dataclasses import replace
from typing import Final

from simcore.kernel.money import times

from tst.sim.calendar import turn_to_ym
from tst.sim.data_models import Balance, GameData, Role
from tst.sim.ledger import CASH, GENERAL_ADMIN, LedgerEntry, ledger_line
from tst.sim.log import LogItem, inbox_item
from tst.sim.people.models import PA_KEY, Person, role_ability
from tst.sim.people.reveal import revealed_range
from tst.sim.state import GameState, with_person
from tst.sim.talent import scouts as sc
from tst.sim.talent.models import Course, TrainingBudget

HIRING_AREA: Final = "hiring"  # 40.1: the area whose owner spends a unit's training budget
LEARNING: Final = "learning"  # 68.1's ambitions
NO_MORALE: Final = ("money", "title")  # ambitions a course leaves unmoved (69.7)
MID_UP: Final = ("mid", "senior", "lead", "exec")  # levels a delegate books `advanced` for


def centre_live(state: GameState, company_id: int, balance: Balance) -> bool:
    kind = balance.talent.training.centre_kind
    return any(
        f.company_id == company_id and f.kind == kind and f.status == "live"
        for f in state.facilities
    )


def course_cost(state: GameState, company_id: int, level: str, balance: Balance) -> int:
    tb = balance.talent.training
    cents = tb.courses[level].cost_cents
    if centre_live(state, company_id, balance):
        cents = times(cents, 1 - tb.centre_cost_cut)
    return cents


def course_gain(state: GameState, company_id: int, level: str, balance: Balance) -> float:
    tb = balance.talent.training
    gain = tb.courses[level].gain
    return gain * (1 + tb.centre_gain) if centre_live(state, company_id, balance) else gain


def room(person: Person, role: Role, balance: Balance) -> float:
    ca = role_ability(person.skills, role)
    span = balance.talent.training.room_span
    return min(1.0, max(0.0, (person.potential_ability - ca) / span))


def family_skills(role: Role, family: str, data: GameData) -> list[str]:
    groups = sc.skill_groups(data)
    return [k for k in (*role.primary, *role.secondary) if groups.get(k) == family]


def book(
    state: GameState,
    company_id: int,
    person_id: int,
    family: str,
    level: str,
    balance: Balance,
    data: GameData,
) -> tuple[GameState, LedgerEntry, Course]:
    """A course booked and paid (6900_general_admin); the caller checks who may book."""
    months = balance.talent.training.courses[level].months
    cost = course_cost(state, company_id, level, balance)
    course = Course(
        company_id,
        person_id,
        family,
        level,
        state.turn,
        state.turn + months - 1,
        course_gain(state, company_id, level, balance),
        cost,
    )
    courses = tuple(sorted([*state.talent.courses, course], key=lambda c: c.person_id))
    state = sc.with_talent(state, replace(state.talent, courses=courses))
    person = state.person(person_id)
    entry = LedgerEntry(
        state.turn,
        company_id,
        f"Training: {person.first_name} {person.last_name}",
        (ledger_line(GENERAL_ADMIN, cost), ledger_line(CASH, -cost)),
    )
    return state, entry, course


def course_load(
    state: GameState, load: dict[int, float] | None, balance: Balance
) -> dict[int, float]:
    """68.4's output factors times 1 - time_share for everyone on a course this month."""
    out = dict(load or {})
    share = 1 - balance.talent.training.time_share
    for c in state.talent.courses:
        if c.start_turn <= state.turn <= c.end_turn:
            out[c.person_id] = out.get(c.person_id, 1.0) * share
    return out


def _displayed_gap(state: GameState, company_id: int, person: Person, role: Role) -> float:
    """Displayed PA midpoint minus the CA of displayed skill midpoints (the company's view)."""
    reveal = state.reveal(company_id, person.id)
    if reveal is None:
        return 0.0
    mids = {k: sum(revealed_range(person, reveal, k)) / 2 for k in (*role.primary, *role.secondary)}
    skills = person.skills.updated(mids)
    pa = sum(revealed_range(person, reveal, PA_KEY)) / 2
    return pa - role_ability(skills, role)


def _end_course(state: GameState, course: Course, balance: Balance) -> tuple[GameState, LogItem]:
    from tst.sim.actions.org import bump_morale
    from tst.sim.people.reasons import add_reason

    tb = balance.talent.training
    record = state.careers.record(course.person_id)
    ambitions = record.ambitions if record is not None else ()
    if LEARNING in ambitions:
        morale = float(tb.learning_morale)
    elif any(a in ambitions for a in NO_MORALE):
        morale = 0.0
    else:
        morale = float(tb.other_morale)
    if morale:
        state = bump_morale(state, course.person_id, morale)
        state = add_reason(state, course.person_id, "training", morale, balance)
    person = state.person(course.person_id)
    log = inbox_item(
        state.turn,
        course.company_id,
        "course_finished",
        link_kind="person",
        link_id=person.id,
        name=f"{person.first_name} {person.last_name}",
        family=course.family,
    )
    return state, log


def courses_month(
    state: GameState, balance: Balance, data: GameData
) -> tuple[GameState, list[LogItem]]:
    """Each month of a course raises the family's role skills; the last month ends it."""
    if not state.talent.courses:
        return state, []
    logs: list[LogItem] = []
    kept: list[Course] = []
    for c in state.talent.courses:
        e = state.employment_of(c.person_id)
        if e is None or e.company_id != c.company_id or e.status == "ended":
            continue  # they left: the course lapses
        if c.start_turn <= state.turn <= c.end_turn:
            person = state.person(c.person_id)
            role = data.role(e.role)
            months = c.end_turn - c.start_turn + 1
            step = c.gain / months * room(person, role, balance)
            keys = family_skills(role, c.family, data)
            if step > 0 and keys:
                skills = person.skills.updated({k: person.skills[k] + step for k in keys})
                state = with_person(state, replace(person, skills=skills))
        if state.turn >= c.end_turn:
            state, log = _end_course(state, c, balance)
            logs.append(log)
        else:
            kept.append(c)
    state = sc.with_talent(state, replace(state.talent, courses=tuple(kept)))
    return state, logs


def budgets_month(
    state: GameState, balance: Balance, data: GameData
) -> tuple[GameState, list[LedgerEntry], list[LogItem]]:
    """A unit's budget (69.7): the hiring area's owner books one course a month, under their
    money limit, for the member with the widest displayed gap not on a course."""
    if not state.talent.budgets:
        return state, [], []
    year = turn_to_ym(state.turn)[0]
    entries: list[LedgerEntry] = []
    logs: list[LogItem] = []
    out: list[TrainingBudget] = []
    for b in state.talent.budgets:
        if b.year != year:
            b = replace(b, year=year, spent_cents=0)
        owner = state.area_owner(b.company_id, HIRING_AREA)
        on_course = {c.person_id for c in state.talent.courses}
        members = [
            e
            for e in state.staff(b.company_id)
            if e.unit_id == b.unit_id and e.status == "active" and e.person_id not in on_course
        ]
        if owner is not None and members:
            best = None
            best_gap = 0.0
            for e in sorted(members, key=lambda e: e.person_id):
                role = data.role(e.role)
                gap = _displayed_gap(state, b.company_id, state.person(e.person_id), role)
                if gap > best_gap:
                    best, best_gap = e, gap
            if best is not None:
                level = "advanced" if best.level in MID_UP else "foundation"
                cost = course_cost(state, b.company_id, level, balance)
                if cost < owner.limit_cents and b.spent_cents + cost <= b.cents_year:
                    family = sc.role_family(data.role(best.role), data)
                    state, entry, _ = book(
                        state, b.company_id, best.person_id, family, level, balance, data
                    )
                    entries.append(entry)
                    b = replace(b, spent_cents=b.spent_cents + cost)
                    person = state.person(best.person_id)
                    logs.append(
                        inbox_item(
                            state.turn,
                            b.company_id,
                            "course_booked_by_delegate",
                            link_kind="person",
                            link_id=person.id,
                            name=f"{person.first_name} {person.last_name}",
                            level=level,
                            cost_cents=cost,
                        )
                    )
        out.append(b)
    return sc.with_talent(state, replace(state.talent, budgets=tuple(out))), entries, logs


def training_month(
    state: GameState, balance: Balance, data: GameData
) -> tuple[GameState, list[LedgerEntry], list[LogItem]]:
    state, entries, logs = budgets_month(state, balance, data)
    state, more = courses_month(state, balance, data)
    return state, entries, logs + more
