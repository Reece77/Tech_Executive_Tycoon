"""The talent pipeline's actions (docs/formulas.md 69, M70; ADR-0014: they take effect at once).

Scouting (69.1-69.3): `assign_scout`, `end_scout`, `shortlist`, `dismiss_prospect`, `watch`,
`stop_watching`, `approach_prospect`. Universities (69.5): `sign_partnership`,
`end_partnership`, `take_intern`, `offer_place`. Training (69.7): `book_course`,
`set_training_budget`, `build_training_centre`."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final, Literal

from tst.sim.calendar import format_turn, ym_to_turn
from tst.sim.data_models import Balance, GameData
from tst.sim.errors import InsufficientCashError, InvalidActionError
from tst.sim.hiring.models import Candidate, Search
from tst.sim.ledger import LedgerBalances
from tst.sim.log import inbox_item
from tst.sim.state import GameState, with_candidate, with_search
from tst.sim.talent import academy as ac
from tst.sim.talent import scouts as sc
from tst.sim.talent.config import FAMILIES, PARTNERSHIP_KINDS, PartnershipKind
from tst.sim.talent.models import (
    Assignment,
    Intern,
    Partnership,
    Place,
    PoolEntry,
    TrainingBudget,
)

if TYPE_CHECKING:
    from tst.sim.actions.hiring import Outcome

NETWORK_CHANNEL: Final = "network"
POACH_CHANNEL: Final = "poach"


@dataclass(frozen=True, slots=True)
class AssignScout:
    actor_id: int
    scout_id: int
    region: str
    family: str | None = None
    kind: Literal["assign_scout"] = "assign_scout"


@dataclass(frozen=True, slots=True)
class EndScout:
    actor_id: int
    scout_id: int
    kind: Literal["end_scout"] = "end_scout"


@dataclass(frozen=True, slots=True)
class Shortlist:
    actor_id: int
    person_id: int
    on: bool = True
    kind: Literal["shortlist"] = "shortlist"


@dataclass(frozen=True, slots=True)
class DismissProspect:
    actor_id: int
    person_id: int
    kind: Literal["dismiss_prospect"] = "dismiss_prospect"


@dataclass(frozen=True, slots=True)
class Watch:
    actor_id: int
    scout_id: int
    person_id: int
    kind: Literal["watch"] = "watch"


@dataclass(frozen=True, slots=True)
class StopWatching:
    actor_id: int
    person_id: int
    kind: Literal["stop_watching"] = "stop_watching"


@dataclass(frozen=True, slots=True)
class ApproachProspect:
    actor_id: int
    person_id: int
    kind: Literal["approach_prospect"] = "approach_prospect"


@dataclass(frozen=True, slots=True)
class SignPartnership:
    actor_id: int
    university: str
    partnership: PartnershipKind
    kind: Literal["sign_partnership"] = "sign_partnership"


@dataclass(frozen=True, slots=True)
class EndPartnership:
    actor_id: int
    university: str
    partnership: PartnershipKind
    kind: Literal["end_partnership"] = "end_partnership"


@dataclass(frozen=True, slots=True)
class TakeIntern:
    actor_id: int
    person_id: int
    kind: Literal["take_intern"] = "take_intern"


@dataclass(frozen=True, slots=True)
class OfferPlace:
    actor_id: int
    person_id: int
    kind: Literal["offer_place"] = "offer_place"


@dataclass(frozen=True, slots=True)
class BookCourse:
    actor_id: int
    person_id: int
    family: str
    level: str
    kind: Literal["book_course"] = "book_course"


@dataclass(frozen=True, slots=True)
class SetTrainingBudget:
    actor_id: int
    unit_id: int
    cents_year: int  # 0 removes the budget
    kind: Literal["set_training_budget"] = "set_training_budget"


@dataclass(frozen=True, slots=True)
class BuildTrainingCentre:
    actor_id: int
    region: str
    capacity: int  # seats
    kind: Literal["build_training_centre"] = "build_training_centre"


type TalentAction = (
    AssignScout
    | EndScout
    | Shortlist
    | DismissProspect
    | Watch
    | StopWatching
    | ApproachProspect
    | SignPartnership
    | EndPartnership
    | TakeIntern
    | OfferPlace
    | BookCourse
    | SetTrainingBudget
    | BuildTrainingCentre
)
TALENT_TYPES: Final[dict[str, type]] = {
    "assign_scout": AssignScout,
    "end_scout": EndScout,
    "shortlist": Shortlist,
    "dismiss_prospect": DismissProspect,
    "watch": Watch,
    "stop_watching": StopWatching,
    "approach_prospect": ApproachProspect,
    "sign_partnership": SignPartnership,
    "end_partnership": EndPartnership,
    "take_intern": TakeIntern,
    "offer_place": OfferPlace,
    "book_course": BookCourse,
    "set_training_budget": SetTrainingBudget,
    "build_training_centre": BuildTrainingCentre,
}


def _scout_of(state: GameState, company_id: int, scout_id: int) -> None:
    e = state.employment_of(scout_id)
    if e is None or e.company_id != company_id or e.status != "active":
        raise InvalidActionError("they are not on your active staff")
    if e.role != sc.SCOUT_ROLE:
        raise InvalidActionError("only a talent scout can be assigned or watch")


def _entry(state: GameState, company_id: int, person_id: int) -> PoolEntry:
    entry = state.talent.entry(company_id, person_id)
    if entry is None:
        raise InvalidActionError("they are not in your talent pool")
    return entry


def _put_entry(state: GameState, old: PoolEntry, new: PoolEntry | None) -> GameState:
    pool = [e for e in state.talent.pool if e is not old]
    if new is not None:
        pool.append(new)
    return sc.with_talent(state, replace(state.talent, pool=sc.sorted_pool(pool)))


def apply_scouting(
    state: GameState,
    action: TalentAction,
    balance: Balance,
    data: GameData,
    balances: LedgerBalances,
) -> Outcome:
    from tst.sim.actions.hiring import Outcome, acting_company, spend_energy

    company_id = acting_company(state, action.actor_id)
    t = state.talent
    match action:
        case AssignScout():
            _scout_of(state, company_id, action.scout_id)
            if action.region not in data.region_keys:
                raise InvalidActionError(f"unknown region {action.region!r}")
            if action.family is not None and action.family not in FAMILIES:
                raise InvalidActionError(f"unknown skill family {action.family!r}")
            state = spend_energy(
                state, action.actor_id, "assign_scout", balance, cost=balance.talent.energy.assign
            )
            spec = sc.specialism(state, company_id, action.scout_id, data)
            new = Assignment(
                action.scout_id, company_id, action.region, action.family, spec, state.turn
            )
            others = [a for a in t.assignments if a.scout_id != action.scout_id]
            state = sc.with_talent(
                state, replace(t, assignments=sc.sorted_assignments([*others, new]))
            )
            name = state.person(action.scout_id)
            log = inbox_item(
                state.turn,
                company_id,
                "scout_assigned",
                link_kind="person",
                link_id=action.scout_id,
                name=f"{name.first_name} {name.last_name}",
                region=data.region(action.region).label,
            )
            return Outcome(state, (), (log,))
        case EndScout():
            a = t.assignment(action.scout_id)
            if a is None or a.company_id != company_id:
                raise InvalidActionError("they have no assignment")
            pool = [
                replace(e, watcher_id=None) if e.watcher_id == action.scout_id else e
                for e in t.pool
            ]
            others = [x for x in t.assignments if x is not a]
            return Outcome(
                sc.with_talent(
                    state,
                    replace(t, assignments=tuple(others), pool=sc.sorted_pool(pool)),
                )
            )
        case Shortlist():
            entry = _entry(state, company_id, action.person_id)
            new_entry = replace(
                entry, shortlisted=action.on, watcher_id=entry.watcher_id if action.on else None
            )
            return Outcome(_put_entry(state, entry, new_entry))
        case DismissProspect():
            entry = _entry(state, company_id, action.person_id)
            from tst.sim.talent.pool import drop_people

            state = _put_entry(state, entry, None)
            return Outcome(drop_people(state, {action.person_id}))
        case Watch():
            _scout_of(state, company_id, action.scout_id)
            if t.assignment(action.scout_id) is None:
                raise InvalidActionError("assign the scout to a region first")
            entry = _entry(state, company_id, action.person_id)
            if not entry.shortlisted:
                raise InvalidActionError("shortlist them before a scout watches them")
            watching = [e for e in t.pool if e.watcher_id == action.scout_id]
            if len(watching) >= balance.talent.scout.capacity and entry.watcher_id != (
                action.scout_id
            ):
                raise InvalidActionError(
                    f"a scout watches at most {balance.talent.scout.capacity} people"
                )
            return Outcome(_put_entry(state, entry, replace(entry, watcher_id=action.scout_id)))
        case StopWatching():
            entry = _entry(state, company_id, action.person_id)
            return Outcome(_put_entry(state, entry, replace(entry, watcher_id=None)))
        case ApproachProspect():
            return _approach(state, action, company_id, balance, data)
        case SignPartnership() | EndPartnership():
            return _partnership(state, action, company_id, balance, data)
        case TakeIntern():
            return _take_intern(state, action, company_id, balance)
        case OfferPlace():
            return _offer_place(state, action, company_id, balance)
        case BookCourse():
            return _book_course(state, action, company_id, balance, data)
        case SetTrainingBudget():
            return _set_budget(state, action, company_id)
        case BuildTrainingCentre():
            return _build_centre(state, action, company_id, balance, data, balances)


def _approach(
    state: GameState,
    action: ApproachProspect,
    company_id: int,
    balance: Balance,
    data: GameData,
) -> Outcome:
    """69.3: the prospect becomes a candidate on a one-person search, closed at once."""
    from tst.sim.actions.hiring import Outcome, spend_energy

    entry = _entry(state, company_id, action.person_id)
    if state.candidate(action.person_id) is not None:
        raise InvalidActionError("they are already a candidate")
    person = state.person(action.person_id)
    employment = state.employment_of(action.person_id)
    if employment is not None and employment.company_id == company_id:
        raise InvalidActionError("they already work for you")
    role = employment.role if employment is not None else person.role
    if role is None or role not in {r.key for r in data.roles}:
        raise InvalidActionError("they have no role you can hire them for")
    state = spend_energy(
        state, action.actor_id, "approach_prospect", balance, cost=balance.talent.energy.approach
    )
    poach = employment is not None
    search_id, ids = state.next_ids.take("search")
    state = state.evolve(next_ids=ids)
    search = Search(
        id=search_id,
        company_id=company_id,
        role=role,
        channel=POACH_CHANNEL if poach else NETWORK_CHANNEL,
        actor_id=action.actor_id,
        opened_turn=state.turn,
        status="closed",
        closed_turn=state.turn,
        rival_id=employment.company_id if employment is not None else None,
    )
    state = with_search(state, search)
    state = with_candidate(
        state,
        Candidate(
            person_id=action.person_id,
            company_id=company_id,
            search_id=search_id,
            channel=search.channel,
            created_turn=state.turn,
            expires_turn=state.turn + balance.hiring.candidate_shelf_turns,
        ),
    )
    state = _put_entry(state, entry, replace(entry, approached_turn=state.turn))
    log = inbox_item(
        state.turn,
        company_id,
        "prospect_approached",
        link_kind="person",
        link_id=action.person_id,
        name=f"{person.first_name} {person.last_name}",
    )
    return Outcome(state, (), (log,))


def _partnership(
    state: GameState,
    action: SignPartnership | EndPartnership,
    company_id: int,
    balance: Balance,
    data: GameData,
) -> Outcome:
    """69.5: a research grant or careers partnership, its first year's fee paid at signing."""
    from tst.sim.actions.hiring import Outcome, spend_energy

    if data.universities is None:
        raise InvalidActionError("no universities in the data")
    if action.partnership not in PARTNERSHIP_KINDS:
        raise InvalidActionError(f"unknown partnership {action.partnership!r}")
    try:
        university = data.universities.require(action.university)
    except KeyError:
        raise InvalidActionError(f"unknown university {action.university!r}") from None
    t = state.talent
    current = next(
        (
            p
            for p in t.partnerships
            if p.company_id == company_id
            and p.university == university.key
            and p.kind == action.partnership
        ),
        None,
    )
    if isinstance(action, EndPartnership):
        if current is None:
            raise InvalidActionError("there is no such partnership")
        rest = [p for p in t.partnerships if p is not current]
        return Outcome(sc.with_talent(state, replace(t, partnerships=tuple(rest))))
    if current is not None:
        raise InvalidActionError("that partnership is already signed")
    state = spend_energy(
        state, action.actor_id, "sign_partnership", balance, cost=balance.talent.energy.partnership
    )
    new = Partnership(
        company_id, university.key, action.partnership, state.turn, state.turn + ac.YEAR
    )
    state = sc.with_talent(
        state, replace(state.talent, partnerships=ac.sorted_partnerships([*t.partnerships, new]))
    )
    entry = ac.fee_entry(state.turn, company_id, university, action.partnership, balance)
    log = inbox_item(
        state.turn,
        company_id,
        "partnership_signed",
        link_kind="universities",
        university=university.name,
        partnership="research grant" if action.partnership == "research" else "careers partnership",
        fee_cents=ac.partnership_fee(university, action.partnership, balance),
    )
    return Outcome(state, (entry,), (log,))


def _take_intern(
    state: GameState, action: TakeIntern, company_id: int, balance: Balance
) -> Outcome:
    """69.5: a student from the pool, taken in April or May, joins in June."""
    from tst.sim.actions.hiring import Outcome

    ib = balance.talent.intern
    entry = _entry(state, company_id, action.person_id)
    if entry.source != "student":
        raise InvalidActionError("only a student can intern")
    month = ac.month_of(state.turn)
    if not balance.talent.university.class_month <= month < ib.start_month:
        raise InvalidActionError("interns are taken in April and May for the summer")
    if any(x.person_id == action.person_id for x in state.talent.interns):
        raise InvalidActionError("they already intern with you")
    cap = ac.intern_cap(state, company_id, balance)
    if ac.interns_this_summer(state, company_id) >= cap:
        raise InvalidActionError(f"the company takes at most {cap} interns this summer")
    year = ac.year_of(state.turn)
    start = ym_to_turn(year, ib.start_month)
    intern = Intern(company_id, action.person_id, entry.university, start, start + ib.months - 1)
    interns = tuple(sorted([*state.talent.interns, intern], key=lambda x: x.person_id))
    return Outcome(sc.with_talent(state, replace(state.talent, interns=interns)))


def _offer_place(
    state: GameState, action: OfferPlace, company_id: int, balance: Balance
) -> Outcome:
    """69.5: a place to an intern in their last month or so, or to a graduating student."""
    from tst.sim.actions.hiring import Outcome

    if any(p.person_id == action.person_id for p in state.talent.places):
        raise InvalidActionError("they have had an offer of a place")
    month = ac.month_of(state.turn)
    year = ac.year_of(state.turn)
    intake = balance.talent.intake_month
    intern = next(
        (
            x
            for x in state.talent.interns
            if x.person_id == action.person_id and x.company_id == company_id
        ),
        None,
    )
    if intern is not None:
        if not intern.end_turn - 1 <= state.turn <= intern.end_turn:
            raise InvalidActionError("offer an intern a place in their last summer month")
        place = Place(
            company_id,
            action.person_id,
            intern.university,
            state.turn,
            ym_to_turn(year + 1, intake),
            intern=True,
        )
    else:
        entry = _entry(state, company_id, action.person_id)
        if entry.source != "graduate":
            raise InvalidActionError(
                "only a graduating student or an intern can be offered a place"
            )
        if not balance.talent.university.class_month <= month < intake:
            raise InvalidActionError("places for this September are offered April to August")
        place = Place(
            company_id, action.person_id, entry.university, state.turn, ym_to_turn(year, intake)
        )
    places = tuple(sorted([*state.talent.places, place], key=lambda p: p.person_id))
    return Outcome(sc.with_talent(state, replace(state.talent, places=places)))


def _book_course(
    state: GameState, action: BookCourse, company_id: int, balance: Balance, data: GameData
) -> Outcome:
    """69.7: one course at a time, for an active member of staff, paid at booking."""
    from tst.sim.actions.hiring import Outcome
    from tst.sim.talent import training as tr

    e = state.employment_of(action.person_id)
    if e is None or e.company_id != company_id or e.status != "active":
        raise InvalidActionError("they are not on your active staff")
    if state.person(action.person_id).is_founder:
        raise InvalidActionError("the founder does not take courses")
    if action.family not in FAMILIES:
        raise InvalidActionError(f"unknown skill family {action.family!r}")
    if action.level not in balance.talent.training.courses:
        raise InvalidActionError(f"unknown course level {action.level!r}")
    if state.talent.course(action.person_id) is not None:
        raise InvalidActionError("they are on a course already")
    if not tr.family_skills(data.role(e.role), action.family, data):
        raise InvalidActionError("their role uses no skill of that family")
    state, entry, course = tr.book(
        state, company_id, action.person_id, action.family, action.level, balance, data
    )
    person = state.person(action.person_id)
    log = inbox_item(
        state.turn,
        company_id,
        "course_booked",
        link_kind="person",
        link_id=person.id,
        name=f"{person.first_name} {person.last_name}",
        level=action.level,
        family=action.family,
        cost_cents=course.cost_cents,
    )
    return Outcome(state, (entry,), (log,))


def _set_budget(state: GameState, action: SetTrainingBudget, company_id: int) -> Outcome:
    from tst.sim.actions.hiring import Outcome
    from tst.sim.actions.org import active_unit

    if action.cents_year < 0:
        raise InvalidActionError("a budget cannot be negative")
    active_unit(state, company_id, action.unit_id)
    t = state.talent
    rest = [
        b for b in t.budgets if not (b.company_id == company_id and b.unit_id == action.unit_id)
    ]
    if action.cents_year:
        old = next((b for b in t.budgets if b not in rest), None)
        year = ac.year_of(state.turn)
        spent = old.spent_cents if old is not None and old.year == year else 0
        rest.append(TrainingBudget(company_id, action.unit_id, action.cents_year, year, spent))
    budgets = tuple(sorted(rest, key=lambda b: (b.company_id, b.unit_id)))
    return Outcome(sc.with_talent(state, replace(t, budgets=budgets)))


def _build_centre(
    state: GameState,
    action: BuildTrainingCentre,
    company_id: int,
    balance: Balance,
    data: GameData,
    balances: LedgerBalances,
) -> Outcome:
    """69.7: a training centre on the generic lifecycle (as M39's depot)."""
    from tst.sim.actions.hiring import Outcome, spend_energy
    from tst.sim.facilities import lifecycle
    from tst.sim.ledger import CASH, account_balance

    kind_key = balance.talent.training.centre_kind
    kind = balance.facility.kinds[kind_key]
    sizes = kind.sizes or balance.facility.sizes
    if action.capacity not in sizes:
        raise InvalidActionError(f"a training centre seats {', '.join(f'{s:,}' for s in sizes)}")
    if action.region not in data.region_keys:
        raise InvalidActionError(f"unknown region {action.region!r}")
    q = lifecycle.quote(state, company_id, kind_key, action.region, action.capacity, balance, data)
    if account_balance(balances, company_id, CASH) < q.monthly_capex_cents:
        raise InsufficientCashError("the first month's build needs more cash")
    state = spend_energy(
        state, action.actor_id, "build_facility", balance, cost=balance.facility.build_energy
    )
    state, facility = lifecycle.order_build(state, company_id, q)
    log = inbox_item(
        state.turn,
        company_id,
        "training_centre_ordered",
        link_kind="training",
        seats=f"{q.capacity:,}",
        region=data.region(action.region).label,
        capex_cents=q.capex_cents,
        months=q.build_months,
        ready=format_turn(facility.ready_turn),
    )
    return Outcome(state, (), (log,))
