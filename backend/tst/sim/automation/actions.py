"""The player's automation actions (docs/formulas.md 40.1-40.2, 40.8; ADR-0014).

Giving, changing or taking back an area is immediate and costs automation.change_energy; its
settings (limit, priority, routine events, bold claims) are free. Giving an existing seat area
to its seat holder also gives the seat its authority (24.1): the two are one setting. Taking an
area back within automation.take_back_months of giving it costs a high-ego owner morale once.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Final, Literal

from tst.sim.actions.hiring import Outcome, acting_company, spend_energy
from tst.sim.automation import owners, scope, succession
from tst.sim.automation.config import AREA_SEAT_RULE
from tst.sim.automation.models import AreaOwner, Deputy, HeadcountTarget
from tst.sim.data_models import Balance, GameData
from tst.sim.errors import InvalidActionError, OrgRuleError
from tst.sim.ledger import CASH, LedgerBalances, account_balance
from tst.sim.log import inbox_item
from tst.sim.org.models import Authority
from tst.sim.scale import clamp_morale
from tst.sim.state import (
    GameState,
    with_area_owner,
    with_authority,
    with_headcount_target,
    with_person_state,
    without_area_owner,
)

ENERGY_KEY: Final = "set_area_owner"


@dataclass(frozen=True, slots=True)
class SetAreaOwner:
    """Give an area to a person, or move it to another (40.1). `limit_cents` None: the default
    (40.2); `priority` None: after the person's other areas."""

    actor_id: int
    area: str
    person_id: int
    limit_cents: int | None = None
    priority: int | None = None
    company_id: int | None = None  # M27b: a subsidiary of the group; None: the player's company
    kind: Literal["set_area_owner"] = "set_area_owner"


@dataclass(frozen=True, slots=True)
class TakeBackArea:
    """Manage an area yourself again (40.1)."""

    actor_id: int
    area: str
    company_id: int | None = None  # M27b: a subsidiary of the group; None: the player's company
    kind: Literal["take_back_area"] = "take_back_area"


@dataclass(frozen=True, slots=True)
class SetAreaSettings:
    """An owned area's settings (40.2, 40.3, 40.5, 40.6); None keeps a value. Free."""

    actor_id: int
    area: str
    limit_cents: int | None = None
    priority: int | None = None
    answer_events: bool | None = None
    allow_bold: bool | None = None
    company_id: int | None = None  # M27b: a subsidiary of the group; None: the player's company
    budget_cents: int | None = None  # M27b: the area's yearly budget (exploration, lobbying, ...)
    guardrails: tuple[tuple[str, float], ...] | None = None  # M27b: the area's guardrails
    kind: Literal["set_area_settings"] = "set_area_settings"


@dataclass(frozen=True, slots=True)
class SetHeadcountTarget:
    """A unit's headcount in one role, which the Hiring owner fills (M27b sub-task 9). A
    target of 0 removes it. Free, like an area's other settings."""

    actor_id: int
    unit_id: int
    role: str
    target: int
    company_id: int | None = None  # a subsidiary of the group; None: the player's company
    kind: Literal["set_headcount_target"] = "set_headcount_target"


@dataclass(frozen=True, slots=True)
class SetDeputy:
    """Name an area's deputy, or agree to the one its owner proposed (70.1, M76); `person_id`
    None: clear the deputy, or turn the proposal down. Free."""

    actor_id: int
    area: str
    person_id: int | None
    company_id: int | None = None  # a subsidiary of the group; None: the player's company
    kind: Literal["set_deputy"] = "set_deputy"


@dataclass(frozen=True, slots=True)
class AcceptDeputies:
    """Agree to every deputy the owners have proposed, in every company of the group (70.1)."""

    actor_id: int
    kind: Literal["accept_deputies"] = "accept_deputies"


type AutomationAction = (
    SetAreaOwner | TakeBackArea | SetAreaSettings | SetHeadcountTarget | SetDeputy | AcceptDeputies
)

ACTION_TYPES: dict[str, type] = {
    "set_area_owner": SetAreaOwner,
    "take_back_area": TakeBackArea,
    "set_area_settings": SetAreaSettings,
    "set_headcount_target": SetHeadcountTarget,
    "set_deputy": SetDeputy,
    "accept_deputies": AcceptDeputies,
}

MAX_TARGET: Final = 1_000  # tunable-exempt: a sanity bound on one unit's target in one role


def set_headcount_target(state: GameState, action: SetHeadcountTarget, data: GameData) -> Outcome:
    company = _founder_only(state, action.actor_id, action.company_id)
    unit = next((u for u in state.units if u.id == action.unit_id), None)
    if unit is None or unit.company_id != company:
        raise InvalidActionError(f"no unit {action.unit_id} in this company")
    if action.role not in {r.key for r in data.roles} or action.role == "founder":
        raise InvalidActionError(f"unknown role {action.role!r}")
    if not 0 <= action.target <= MAX_TARGET:
        raise InvalidActionError(f"a target is 0 to {MAX_TARGET}")
    target = HeadcountTarget(company, action.unit_id, action.role, action.target, state.turn)
    return Outcome(with_headcount_target(state, target))


def _check_area(area: str, b: Balance) -> None:
    if area not in b.automation.areas:
        raise InvalidActionError(f"no area {area!r}")


def _founder_only(state: GameState, actor_id: int, company_id: int | None = None) -> int:
    company = acting_company(state, actor_id)
    if not state.person(actor_id).is_founder:
        raise OrgRuleError("only the founder hands out areas")
    if company_id is None or company_id == company:
        return company
    if company != state.player.id or not scope.in_scope(state, company_id):
        raise OrgRuleError("only the group's own subsidiaries can be automated")
    return company_id  # M27b (sub-task 1): a subsidiary of the player's group


def _anchors(state: GameState, company: int) -> tuple[tuple[int, str, int], ...]:
    """Every priced segment's price now: pricing moves only within its band of these (40.6)."""
    out = []
    for product in state.company_products(company):
        for seg in state.segments_of(product.id):
            if seg.price_cents is not None:
                out.append((product.id, seg.segment, seg.price_cents))
    return tuple(sorted(out))


def give_seat(
    state: GameState, company: int, area: str, person_id: int, b: Balance, data: GameData
) -> GameState:
    """Existing seat areas given to the seat holder: the seat's authority is the same setting
    (40.1). Pricing keeps anchors for every price, self-serve and devices too (40.6)."""
    from tst.sim.actions.authority import guardrails_for, sales_anchors

    seat = AREA_SEAT_RULE.get(area)
    if area == "pricing":
        current = state.authority(company, "cro")
        known = {(p, s) for p, s, _ in current.price_anchors} if current is not None else set()
        extra = tuple(a for a in _anchors(state, company) if (a[0], a[1]) not in known)
        if current is None:
            rails = guardrails_for(None, "cro", (), state, company, b, data)
            current = Authority(
                company, "cro", False, rails, state.turn, sales_anchors(state, company, data)
            )
        state = with_authority(
            state, replace(current, price_anchors=tuple(sorted((*current.price_anchors, *extra))))
        )
    if seat is None or state.seat_holder(company, seat) != person_id:
        return state
    current = state.authority(company, seat)
    if current is not None and current.enabled:
        return state
    rails = guardrails_for(current, seat, (), state, company, b, data)
    anchors = current.price_anchors if current is not None else ()
    if seat == "cro":
        known = {(p, s) for p, s, _ in anchors}
        anchors = tuple(
            sorted(
                (
                    *anchors,
                    *(a for a in sales_anchors(state, company, data) if (a[0], a[1]) not in known),
                )
            )
        )
    return with_authority(state, Authority(company, seat, True, rails, state.turn, anchors))


def set_area_owner(
    state: GameState,
    action: SetAreaOwner,
    balance: Balance,
    data: GameData,
    balances: LedgerBalances,
) -> Outcome:
    _check_area(action.area, balance)
    company = _founder_only(state, action.actor_id, action.company_id)
    if state.person(action.person_id).is_founder:
        raise OrgRuleError("the founder is the player: manage the area yourself instead")
    kind = owners.owner_kind(state, company, action.area, action.person_id, balance)
    if kind is None:
        fix = owners.cant_automate(state, company, action.area, balance, data)
        raise OrgRuleError(
            f"{state.person(action.person_id).first_name} cannot run "
            f"{owners.area_def(balance, action.area).label}" + (f": {fix}" if fix else "")
        )
    if action.limit_cents is not None and action.limit_cents < 0:
        raise InvalidActionError("a money limit cannot be negative")
    current = state.area_owner(company, action.area)
    if current is not None and current.person_id == action.person_id:
        raise InvalidActionError("nothing changes")
    state = spend_energy(
        state, action.actor_id, ENERGY_KEY, balance, cost=balance.automation.change_energy
    )
    priority = (
        action.priority
        if action.priority is not None
        else succession.next_priority(state, company, action.person_id)
    )
    # M76 (70.2): an area that moves, or a vacant one, keeps its terms
    vacant = state.succession.vacancy(company, action.area)
    if current is not None:
        owner = replace(
            current, person_id=action.person_id, priority=priority, since_turn=state.turn
        )
    elif vacant is not None:
        owner = succession.owner_from(vacant, action.person_id, priority, state.turn)
    else:
        limit = owners.default_limit(account_balance(balances, company, CASH), balance)
        owner = AreaOwner(company, action.area, action.person_id, limit, priority, state.turn)
    if action.limit_cents is not None:
        owner = replace(owner, limit_cents=action.limit_cents)
    deputy = state.succession.deputy(company, action.area)
    state = succession.forget_area(with_area_owner(state, owner), company, action.area)
    if deputy is not None and deputy.status == "named" and deputy.person_id != owner.person_id:
        state = succession.set_deputy(state, deputy, balance)  # still the player's choice
    state = give_seat(state, company, action.area, action.person_id, balance, data)
    return Outcome(state)


def take_back_area(state: GameState, action: TakeBackArea, balance: Balance) -> Outcome:
    _check_area(action.area, balance)
    company = _founder_only(state, action.actor_id, action.company_id)
    current = state.area_owner(company, action.area)
    if current is None:
        if state.succession.vacancy(company, action.area) is None:
            raise InvalidActionError("you already manage that area")
        # M76 (70.2): a vacant area switched off on purpose, free
        return Outcome(succession.forget_area(state, company, action.area))
    ab = balance.automation
    state = spend_energy(state, action.actor_id, ENERGY_KEY, balance, cost=ab.change_energy)
    state = without_area_owner(state, company, action.area)
    state = succession.forget_area(state, company, action.area)
    seat = AREA_SEAT_RULE.get(action.area)
    if seat is not None:  # the seat's authority goes with its area (40.1)
        a = state.authority(company, seat)
        if a is not None and a.enabled and state.seat_holder(company, seat) == current.person_id:
            state = with_authority(state, replace(a, enabled=False))
    person = state.person(current.person_id)
    sting = ""
    recent = state.turn - current.since_turn < ab.take_back_months
    if recent and person.personality["ego"] >= ab.take_back_ego:
        ps = state.person_state(current.person_id)
        if ps.morale is not None:
            state = with_person_state(
                state, replace(ps, morale=clamp_morale(ps.morale - ab.take_back_morale))
            )
            sting = f" {person.first_name} took it badly: it was given only recently."
    log = inbox_item(
        state.turn,
        company,
        "area_taken_back",
        link_kind="automation",
        area=owners.area_def(balance, action.area).label,
        name=f"{person.first_name} {person.last_name}",
        sting=sting,
    )
    return Outcome(state, (), (log,))


def set_area_settings(state: GameState, action: SetAreaSettings, balance: Balance) -> Outcome:
    _check_area(action.area, balance)
    company = _founder_only(state, action.actor_id, action.company_id)
    current = state.area_owner(company, action.area)
    if current is None:
        raise InvalidActionError("give the area to someone first")
    if action.limit_cents is not None and action.limit_cents < 0:
        raise InvalidActionError("a money limit cannot be negative")
    if action.budget_cents is not None and action.budget_cents < 0:
        raise InvalidActionError("a budget cannot be negative")
    rails = current.guardrails
    if action.guardrails is not None:
        known = owners.area_def(balance, action.area).guardrails
        for key, value in action.guardrails:
            if key not in known:
                raise InvalidActionError(f"no guardrail {key!r} for this area")
            if value < 0:
                raise InvalidActionError("a guardrail cannot be negative")
        merged = dict(current.guardrails) | dict(action.guardrails)
        rails = tuple(sorted(merged.items()))
    new = replace(
        current,
        limit_cents=current.limit_cents if action.limit_cents is None else action.limit_cents,
        priority=current.priority if action.priority is None else action.priority,
        answer_events=current.answer_events
        if action.answer_events is None
        else action.answer_events,
        allow_bold=current.allow_bold if action.allow_bold is None else action.allow_bold,
        budget_cents=current.budget_cents if action.budget_cents is None else action.budget_cents,
        guardrails=rails,
    )
    if new == current:
        raise InvalidActionError("nothing changes")
    return Outcome(with_area_owner(state, new))


def set_deputy(state: GameState, action: SetDeputy, balance: Balance) -> Outcome:
    _check_area(action.area, balance)
    company = _founder_only(state, action.actor_id, action.company_id)
    owner = state.area_owner(company, action.area)
    if owner is None:
        raise InvalidActionError("give the area to someone first")
    current = state.succession.deputy(company, action.area)
    if action.person_id is None:
        if current is None or current.status == "declined":
            raise InvalidActionError("that area has no deputy")
        if current.status == "proposed":
            declined = replace(current, status="declined", since_turn=state.turn)
            return Outcome(succession.set_deputy(state, declined, balance))
        return Outcome(succession.drop_deputy(state, company, action.area))
    if action.person_id == owner.person_id:
        raise OrgRuleError("an area's owner cannot be its deputy too")
    if owners.owner_kind(state, company, action.area, action.person_id, balance) is None:
        raise OrgRuleError(
            f"{state.person(action.person_id).first_name} could not run "
            f"{owners.area_def(balance, action.area).label}, so cannot be its deputy"
        )
    if current is not None and current.person_id == action.person_id and current.status == "named":
        raise InvalidActionError("nothing changes")
    deputy = Deputy(company, action.area, action.person_id, "named", state.turn)
    return Outcome(succession.set_deputy(state, deputy, balance))


def accept_deputies(state: GameState, action: AcceptDeputies, balance: Balance) -> Outcome:
    _founder_only(state, action.actor_id)
    waiting = succession.proposals(state, balance)
    if not waiting:
        raise InvalidActionError("no deputies are waiting for your answer")
    for d in waiting:
        named = replace(d, status="named", since_turn=state.turn)
        state = succession.set_deputy(state, named, balance)
    return Outcome(state)


def apply_automation(
    state: GameState,
    action: AutomationAction,
    balance: Balance,
    data: GameData,
    balances: LedgerBalances,
) -> Outcome:
    match action:
        case SetAreaOwner():
            return set_area_owner(state, action, balance, data, balances)
        case TakeBackArea():
            return take_back_area(state, action, balance)
        case SetAreaSettings():
            return set_area_settings(state, action, balance)
        case SetHeadcountTarget():
            return set_headcount_target(state, action, data)
        case SetDeputy():
            return set_deputy(state, action, balance)
        case AcceptDeputies():
            return accept_deputies(state, action, balance)


def drop_seat_rows(state: GameState, company: int, seat: str) -> GameState:
    """SetAuthority withdrawing a seat's authority takes back its existing area too (40.1)."""
    from tst.sim.automation.config import SEAT_AREA

    area = SEAT_AREA.get(seat)
    owner = state.area_owner(company, area) if area is not None else None
    if area is None or owner is None or owner.person_id != state.seat_holder(company, seat):
        return state
    return succession.forget_area(without_area_owner(state, company, area), company, area)
