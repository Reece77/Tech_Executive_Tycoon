"""Succession: deputies, areas nobody runs, and what is said once (formulas.md 70, M76).

Playtest 8's five delegates resigned one by one, their areas quietly went back to a player who
was on Holiday, and nothing said so for years. Here an owner who leaves hands over to a deputy,
an area with none is vacant until the player deals with it, and staff leaving in numbers is a
fact the stop rules (`tst.sim.alerts`) can read.

`hand_over` runs at month end (after the event director, before the digest) and before the
owners act in phase 2; `month_end` adds the owners' proposals, stalled areas, the month's staff
and the notices. Pure. A deputy is chosen on displayed scores only, never a true one."""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, replace
from typing import Final

import numpy as np

from tst.sim.automation import owners, scope
from tst.sim.automation.models import (
    AreaOwner,
    Deputy,
    Notice,
    StaffMonth,
    Stall,
    StallReason,
    SuccessionState,
    Vacancy,
)
from tst.sim.data_models import LEVELS, Balance, GameData
from tst.sim.log import LogItem, inbox_item
from tst.sim.products.models import Product
from tst.sim.rng import RngFactory
from tst.sim.state import GameState, with_area_owner, without_area_owner

PROPOSAL: Final = 0  # tunable-exempt: stream `succession`'s key family (70.1)
# Areas that can only spend from their yearly budget, so do nothing at 0 (70.2). Government
# affairs is not one: with no lobbying budget it still sees to licences (40.7).
BUDGET_AREAS: Final = frozenset({"exploration", "corp_dev"})
SHARE_PLACES: Final = 9  # tunable-exempt: rounds off binary noise before a share is rounded up


def proposal_draws(
    rng: RngFactory, turn: int, company_id: int, area_index: int
) -> np.random.Generator:
    """Stream `succession` (82), the one call site: (0, company id, area index) a month."""
    return rng.stream(turn, "succession", PROPOSAL, company_id, area_index)


def full_name(state: GameState, person_id: int) -> str:
    """A person's name. Someone who left may no longer be loaded: `departures` keeps a leaver's
    name for `recruit.replace_window` months, and anyone else is a former employee."""
    try:
        person = state.person(person_id)
    except KeyError:
        gone = next((d.name for d in state.departures if d.person_id == person_id), "")
        return gone or "a former employee"
    return f"{person.first_name} {person.last_name}"


def label(state: GameState, company_id: int, area: str, b: Balance) -> str:
    """The area's name, with the subsidiary's in front when it is not the player's own."""
    name = owners.area_def(b, area).label
    if company_id == state.player.id:
        return name
    return f"{state.company(company_id).name}'s {name}"


def joined(names: Iterable[str]) -> str:
    """ "A", "A and B", "A, B and C"."""
    items = list(names)
    if len(items) < 2:  # tunable-exempt: grammar
        return "".join(items)
    return f"{', '.join(items[:-1])} and {items[-1]}"


def with_succession(state: GameState, s: SuccessionState) -> GameState:
    return state if s == state.succession else state.evolve(succession=s)


def _order(b: Balance, company_id: int, area: str) -> tuple[int, int]:
    return company_id, owners.area_index(b, area)


# --- One area's records ------------------------------------------------------------------------


def set_deputy(state: GameState, deputy: Deputy, b: Balance) -> GameState:
    s = state.succession
    rest = [d for d in s.deputies if (d.company_id, d.area) != (deputy.company_id, deputy.area)]
    rows = sorted([*rest, deputy], key=lambda d: _order(b, d.company_id, d.area))
    return with_succession(state, replace(s, deputies=tuple(rows)))


def drop_deputy(state: GameState, company_id: int, area: str) -> GameState:
    s = state.succession
    kept = tuple(d for d in s.deputies if (d.company_id, d.area) != (company_id, area))
    return with_succession(state, replace(s, deputies=kept))


def close_vacancy(state: GameState, company_id: int, area: str) -> GameState:
    s = state.succession
    kept = tuple(v for v in s.vacancies if (v.company_id, v.area) != (company_id, area))
    return with_succession(state, replace(s, vacancies=kept))


def forget_area(state: GameState, company_id: int, area: str) -> GameState:
    """The area was given to someone else or switched off on purpose: its deputy, vacancy and
    stall go."""
    s = state.succession
    here = (company_id, area)
    return with_succession(
        state,
        replace(
            s,
            deputies=tuple(d for d in s.deputies if (d.company_id, d.area) != here),
            vacancies=tuple(v for v in s.vacancies if (v.company_id, v.area) != here),
            stalls=tuple(x for x in s.stalls if (x.company_id, x.area) != here),
        ),
    )


def owner_from(v: Vacancy, person_id: int, priority: int, turn: int) -> AreaOwner:
    """The vacancy's area for a new owner, on the last one's terms."""
    return AreaOwner(
        company_id=v.company_id,
        area=v.area,
        person_id=person_id,
        limit_cents=v.limit_cents,
        priority=priority,
        since_turn=turn,
        answer_events=v.answer_events,
        allow_bold=v.allow_bold,
        budget_cents=v.budget_cents,
        guardrails=v.guardrails,
    )


def _vacancy(state: GameState, o: AreaOwner) -> Vacancy:
    return Vacancy(
        company_id=o.company_id,
        area=o.area,
        person_id=o.person_id,
        name=full_name(state, o.person_id),
        since_turn=state.turn,
        limit_cents=o.limit_cents,
        answer_events=o.answer_events,
        allow_bold=o.allow_bold,
        budget_cents=o.budget_cents,
        guardrails=o.guardrails,
    )


def next_priority(state: GameState, company_id: int, person_id: int) -> int:
    """After the person's other areas (40.1)."""
    theirs = [o.priority for o in state.owners_of(company_id) if o.person_id == person_id]
    return max(theirs, default=-1) + 1


def ready_deputy(state: GameState, o: AreaOwner, b: Balance) -> Deputy | None:
    """The area's named deputy, if they could take it over now."""
    d = state.succession.deputy(o.company_id, o.area)
    if d is None or d.status != "named" or d.person_id == o.person_id:
        return None
    if owners.owner_kind(state, o.company_id, o.area, d.person_id, b) is None:
        return None
    return d


def vacancies(state: GameState, b: Balance) -> tuple[Vacancy, ...]:
    """Every area without an owner now: the open vacancies, less any whose owner has withdrawn
    their notice (`hand_over` gives it back), and the areas whose owner can no longer run them
    with no deputy to step up, which `hand_over` has not reached yet."""
    out = [
        v
        for v in state.succession.vacancies
        if owners.owner_kind(state, v.company_id, v.area, v.person_id, b) is None
    ]
    out += [
        _vacancy(state, o)
        for o in state.area_owners
        if not owners.valid_owner(state, o, b)
        and scope.in_scope(state, o.company_id)
        and ready_deputy(state, o, b) is None
    ]
    return tuple(sorted(out, key=lambda v: _order(b, v.company_id, v.area)))


def unowned_text(state: GameState, open_now: Iterable[Vacancy], b: Balance) -> str:
    """One line for every area without an owner: what they are and who left."""
    rows = list(open_now)
    areas = joined(label(state, v.company_id, v.area, b) for v in rows)
    names = joined(dict.fromkeys(v.name for v in rows))
    one = len(rows) == 1
    return (
        f"{areas} {'has' if one else 'have'} no owner since {names} left: "
        f"give {'it' if one else 'them'} to someone, or switch {'it' if one else 'them'} off."
    )


# --- Handing over (70.1, 70.2) ------------------------------------------------------------------


def _step_up(
    state: GameState, o: AreaOwner, person_id: int, b: Balance, data: GameData
) -> GameState:
    from tst.sim.automation.actions import give_seat

    owner = replace(
        o,
        person_id=person_id,
        priority=next_priority(state, o.company_id, person_id),
        since_turn=state.turn,
    )
    state = drop_deputy(with_area_owner(state, owner), o.company_id, o.area)
    return give_seat(state, o.company_id, o.area, person_id, b, data)


def hand_over(state: GameState, b: Balance, data: GameData) -> tuple[GameState, list[LogItem]]:
    """Owners who left, or lost the seat, role or level the area needs: the named deputy steps
    up on the same terms, else the area is vacant. One inbox line a handover, one a leaver whose
    areas nobody takes. An owner who withdrew their notice gets a vacant area back."""
    if not state.area_owners and not state.succession.vacancies:
        return state, []
    player = state.player.id
    logs: list[LogItem] = []
    back: dict[int, list[str]] = {}
    for v in state.succession.vacancies:
        if not scope.in_scope(state, v.company_id):  # the subsidiary was sold
            state = forget_area(state, v.company_id, v.area)
        elif owners.owner_kind(state, v.company_id, v.area, v.person_id, b) is not None:
            owner = owner_from(
                v, v.person_id, next_priority(state, v.company_id, v.person_id), state.turn
            )
            state = close_vacancy(with_area_owner(state, owner), v.company_id, v.area)
            back.setdefault(v.person_id, []).append(label(state, v.company_id, v.area, b))
    handed: dict[tuple[int, int], list[str]] = {}
    lost: dict[int, list[str]] = {}
    for o in sorted(state.area_owners, key=lambda o: _order(b, o.company_id, o.area)):
        if not scope.in_scope(state, o.company_id):
            state = without_area_owner(state, o.company_id, o.area)
            state = forget_area(state, o.company_id, o.area)
            continue
        if owners.valid_owner(state, o, b):
            continue
        deputy = ready_deputy(state, o, b)
        name = label(state, o.company_id, o.area, b)
        if deputy is not None:
            state = _step_up(state, o, deputy.person_id, b, data)
            handed.setdefault((o.person_id, deputy.person_id), []).append(name)
            continue
        vacant = _vacancy(state, o)
        state = without_area_owner(state, o.company_id, o.area)
        state = forget_area(state, o.company_id, o.area)
        rows = sorted(
            [*state.succession.vacancies, vacant], key=lambda v: _order(b, v.company_id, v.area)
        )
        state = with_succession(state, replace(state.succession, vacancies=tuple(rows)))
        lost.setdefault(o.person_id, []).append(name)
    for person_id, areas in back.items():
        logs.append(
            inbox_item(
                state.turn,
                player,
                "area_kept",
                link_kind="automation",
                name=full_name(state, person_id),
                areas=joined(areas),
            )
        )
    for (left, person_id), areas in handed.items():
        logs.append(
            inbox_item(
                state.turn,
                player,
                "deputy_stepped_up",
                link_kind="automation",
                deputy=full_name(state, person_id),
                name=full_name(state, left),
                areas=joined(areas),
            )
        )
    for left, areas in lost.items():
        logs.append(
            inbox_item(
                state.turn,
                player,
                "area_returned",
                link_kind="automation",
                link_id=left,  # Needs you keeps the item while an area of theirs is vacant
                name=full_name(state, left),
                areas=joined(areas),
                have="has" if len(areas) == 1 else "have",
                they="it" if len(areas) == 1 else "they",
                them="it" if len(areas) == 1 else "them",
            )
        )
    return state, logs


# --- Deputies proposed by the owner (70.1) -----------------------------------------------------


def propose(state: GameState, rng: RngFactory, b: Balance, data: GameData) -> GameState:
    """Each area with an owner and no deputy: the owner's proposal, if anyone could do it."""
    from tst.sim.automation.plan import energy_left

    room: dict[int, int] = {}
    for o in sorted(state.area_owners, key=lambda o: _order(b, o.company_id, o.area)):
        company, area = o.company_id, o.area
        d = state.succession.deputy(company, area)
        turned_down: int | None = None
        if d is not None and d.status == "declined":
            if state.turn - d.since_turn < b.automation.repropose_months:
                continue
            turned_down = d.person_id
        elif d is not None:
            if d.person_id != o.person_id and (
                owners.owner_kind(state, company, area, d.person_id, b) is not None
            ):
                continue  # named, or waiting for the player's answer
            state = drop_deputy(state, company, area)  # they can no longer do it
        cost = owners.area_def(b, area).energy
        people = []
        for person_id, _ in owners.eligible_people(state, company, area, b):
            if person_id in (o.person_id, turned_down):
                continue
            if person_id not in room:
                room[person_id] = energy_left(state, person_id, b, data)
            if room[person_id] >= cost:
                people.append(person_id)
        if not people:
            continue
        people.sort()
        noise = proposal_draws(rng, state.turn, company, owners.area_index(b, area)).normal(
            0.0, b.succession.proposal_sd, size=len(people)
        )
        scored = [
            (owners.shown_area_score(state, company, area, p, b) + float(n), -p)
            for p, n in zip(people, noise, strict=True)
        ]
        best = -max(scored)[1]
        state = set_deputy(state, Deputy(company, area, best, "proposed", state.turn), b)
    return state


def proposals(state: GameState, b: Balance) -> tuple[Deputy, ...]:
    """Proposed deputies waiting for the player, still able to do it."""
    return tuple(
        d
        for d in state.succession.deputies
        if d.status == "proposed"
        and owners.owner_kind(state, d.company_id, d.area, d.person_id, b) is not None
    )


# --- Areas that do nothing (70.2) ---------------------------------------------------------------


def _stall_reason(state: GameState, o: AreaOwner, b: Balance) -> StallReason | None:
    if o.area in BUDGET_AREAS and o.budget_cents <= 0:
        return "budget"
    months = b.succession.stalled_months
    short = {
        d.turn
        for d in state.area_decisions
        if d.company_id == o.company_id
        and d.area == o.area
        and d.person_id == o.person_id
        and d.kind == "no_time"
    }
    if all(state.turn - i in short for i in range(months)):
        return "time"
    return None


WHY: Final[dict[StallReason, str]] = {
    "budget": "no yearly budget",
    "time": "an owner with no time for it",
}


def stalled(state: GameState, b: Balance) -> tuple[GameState, list[LogItem]]:
    """The areas an owner has but that do nothing, and one item for those that start to."""
    before = {(x.company_id, x.area): x for x in state.succession.stalls}
    rows: list[Stall] = []
    new: list[Stall] = []
    for o in sorted(state.area_owners, key=lambda o: _order(b, o.company_id, o.area)):
        reason = _stall_reason(state, o, b)
        if reason is None:
            continue
        old = before.get((o.company_id, o.area))
        if old is not None and old.reason == reason:
            rows.append(old)
            continue
        rows.append(Stall(o.company_id, o.area, reason, state.turn))
        new.append(rows[-1])
    state = with_succession(state, replace(state.succession, stalls=tuple(rows)))
    if not new:
        return state, []
    item = inbox_item(
        state.turn,
        state.player.id,
        "area_stalled",
        link_kind="automation",
        areas=joined(label(state, x.company_id, x.area, b) for x in new),
        verb="is" if len(new) == 1 else "are",
        why="; ".join(f"{label(state, x.company_id, x.area, b)} has {WHY[x.reason]}" for x in new),
    )
    return state, [item]


# --- Staff by month, and what is said once (70.3, 70.4) -----------------------------------------


def is_key(level: str, b: Balance) -> bool:
    return level in LEVELS and LEVELS.index(level) >= LEVELS.index(b.succession.key_min_level)


def _last_notice(s: SuccessionState, kind: str) -> Notice | None:
    return max((n for n in s.notices if n.kind == kind), key=lambda n: n.turn, default=None)


def staff_month(state: GameState, b: Balance) -> GameState:
    """This month end's staff, and the key people who gave notice since the last."""
    cid = state.player.id
    s = state.succession
    counted = {p for m in s.staff for p in m.key_exits}
    staff = state.staff(cid)
    leaving = tuple(
        sorted(
            e.person_id
            for e in staff
            if e.status == "notice"
            and e.end_reason != "fired"
            and is_key(e.level, b)
            and e.person_id not in counted
            and not state.person(e.person_id).is_founder
        )
    )
    keep = max(b.succession.headcount_months, b.succession.key_exit_months)
    rows = tuple(m for m in s.staff if state.turn - keep <= m.turn < state.turn)
    month = StaffMonth(state.turn, len(staff), leaving)
    return with_succession(state, replace(s, staff=(*rows, month)))


def _gone(state: GameState, person_id: int) -> bool:
    e = state.employment_of(person_id)
    return e is None or e.company_id != state.player.id or e.status != "active"


def key_exits_needed(state: GameState, b: Balance) -> int:
    """70.3: at least `key_exits`, and `key_exit_share` of the key people still on staff."""
    keys = sum(
        1
        for e in state.staff(state.player.id)
        if is_key(e.level, b) and not state.person(e.person_id).is_founder
    )
    share = math.ceil(round(b.succession.key_exit_share * keys, SHARE_PLACES))
    return max(b.succession.key_exits, share)


def health(state: GameState, b: Balance) -> tuple[GameState, list[LogItem]]:
    """Key people leaving together, and headcount falling: each said when it is reached."""
    sb, s, turn, player = b.succession, state.succession, state.turn, state.player.id
    logs: list[LogItem] = []
    new: list[Notice] = []
    last = _last_notice(s, "key_exits")
    since = max(turn - sb.key_exit_months, last.turn if last is not None else turn - turn_span(b))
    left = [p for m in s.staff if m.turn > since for p in m.key_exits if _gone(state, p)]
    if len(left) >= key_exits_needed(state, b):
        new.append(Notice("key_exits", turn, len(left)))
        logs.append(
            inbox_item(
                turn,
                player,
                "key_people_leaving",
                n=len(left),
                months=sb.key_exit_months,
                names=joined(full_name(state, p) for p in left),
            )
        )
    last = _last_notice(s, "headcount_fall")
    start = max(turn - sb.headcount_months, last.turn if last is not None else turn - turn_span(b))
    window = [m.headcount for m in s.staff if m.turn >= start]
    if window:
        now, peak = window[-1], max(window)
        high = max(m.turn for m in s.staff if m.turn >= start and m.headcount == peak)
        if peak - now >= sb.headcount_min_loss and now <= peak * (1 - sb.headcount_fall):
            new.append(Notice("headcount_fall", turn, now, peak))
            logs.append(
                inbox_item(
                    turn,
                    player,
                    "headcount_falling",
                    was=peak,
                    now=now,
                    months=months_text(turn - high),
                )
            )
    if new:
        keep = turn - turn_span(b)
        kinds = {n.kind for n in new}
        rest = tuple(
            n
            for n in s.notices
            if n.kind == "launch_ready" or (n.kind not in kinds and n.turn >= keep)
        )
        state = with_succession(state, replace(s, notices=(*rest, *new)))
    return state, logs


def months_text(n: int) -> str:
    return "month" if n == 1 else f"{n} months"


def turn_span(b: Balance) -> int:
    return max(b.succession.headcount_months, b.succession.key_exit_months)


def active_notices(state: GameState, b: Balance) -> tuple[Notice, ...]:
    """The health notices What next still shows: for `headcount_months` (key exits:
    `key_exit_months`) after each was said, unless the staff came back."""
    sb = b.succession
    out: list[Notice] = []
    for n in state.succession.notices:
        age = state.turn - n.turn
        if n.kind == "key_exits" and age <= sb.key_exit_months:
            out.append(n)
        elif n.kind == "headcount_fall" and age <= sb.headcount_months:
            now = len(state.staff(state.player.id))
            if now <= n.was * (1 - sb.headcount_fall):
                out.append(n)
    return tuple(out)


@dataclass(frozen=True, slots=True)
class Ready:
    """A product with nothing left before its launch but, at most, `prices` to set."""

    product: Product
    prices: int


def ready_products(state: GameState, b: Balance, data: GameData) -> tuple[Ready, ...]:
    from tst.sim.actions.products import launch_problems

    out = []
    for p in sorted(state.company_products(state.player.id), key=lambda p: p.id):
        if p.status != "in_development":
            continue
        unpriced = sum(1 for x in state.segments_of(p.id) if x.price_cents is None)
        if len(launch_problems(state, p, b, data)) == unpriced:  # nothing but the prices
            out.append(Ready(p, unpriced))
    return tuple(out)


def launches(state: GameState, b: Balance, data: GameData) -> tuple[GameState, list[LogItem]]:
    """70.4: one inbox line the first time a product could launch."""
    s = state.succession
    building = {
        p.id for p in state.company_products(state.player.id) if p.status == "in_development"
    }
    kept = tuple(n for n in s.notices if n.kind != "launch_ready" or n.ref_id in building)
    said = {n.ref_id for n in kept if n.kind == "launch_ready"}
    fresh = [r for r in ready_products(state, b, data) if r.product.id not in said]
    logs = [
        inbox_item(
            state.turn,
            state.player.id,
            "launch_ready",
            link_kind="product",
            link_id=r.product.id,
            product=r.product.name,
            detail=ready_detail(r),
        )
        for r in fresh
    ]
    notices = (*kept, *(Notice("launch_ready", state.turn, r.product.id) for r in fresh))
    return with_succession(state, replace(s, notices=notices)), logs


def ready_detail(r: Ready) -> str:
    if r.prices == 0:
        return "nothing stands in its way: launch it when you like"
    return f"it only needs {'a price' if r.prices == 1 else f'{r.prices} prices'}"


# --- Owners at risk (70.4) ----------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class AtRisk:
    person_id: int
    areas: tuple[tuple[int, str], ...]  # (company id, area)
    low_morale: bool
    approached: bool


def at_risk(state: GameState, b: Balance) -> tuple[AtRisk, ...]:
    """Owners of areas likely to leave, from what the player sees: morale under
    `at_risk_morale`, or a rival's approach they were told of."""
    from tst.sim.people.approaches import known_approaches

    if not state.area_owners:
        return ()
    asked = {a.person_id for a in known_approaches(state) if a.status == "pending"}
    areas: dict[int, list[tuple[int, str]]] = {}
    for o in sorted(state.area_owners, key=lambda o: _order(b, o.company_id, o.area)):
        areas.setdefault(o.person_id, []).append((o.company_id, o.area))
    out = []
    for person_id, theirs in sorted(areas.items()):
        if owners.owner_kind(state, *theirs[0], person_id, b) is None:
            continue  # already leaving: that is a handover or a vacancy
        morale = state.person_state(person_id).morale
        low = morale is not None and morale < b.succession.at_risk_morale
        if low or person_id in asked:
            out.append(AtRisk(person_id, tuple(theirs), low, person_id in asked))
    return tuple(out)


# --- Month end ----------------------------------------------------------------------------------


def month_end(
    state: GameState, rng: RngFactory, b: Balance, data: GameData
) -> tuple[GameState, tuple[LogItem, ...]]:
    """Phase 12, after the event director and before the digest (70.1)."""
    state, logs = hand_over(state, b, data)
    state = propose(state, rng, b, data)
    state, stall_logs = stalled(state, b)
    state = staff_month(state, b)
    state, health_logs = health(state, b)
    state, launch_logs = launches(state, b, data)
    return state, (*logs, *stall_logs, *health_logs, *launch_logs)
