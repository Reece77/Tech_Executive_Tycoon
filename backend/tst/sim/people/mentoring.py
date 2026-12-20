"""Mentoring and chemistry (docs/formulas.md 68.4, M63).

Mentoring: a pair of a mentor (senior or above) and a mentee (junior or mid) in one company,
whose roles share a skill family; the mentee's growth term x M_pair, the mentor's own output
less `time_cost` a mentee. Chemistry: a unit's members' pairs, from their true relationships
and their months together, x (1 + max_effect x c) on each member's output. Both read true
values (HIDDEN): the API shows a pair's effect and a unit's chemistry only as bands from the
labels the player sees (tst.api.careers_views)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final, Literal

from tst.sim.data_models import Balance, GameData
from tst.sim.errors import InvalidActionError
from tst.sim.people.careers import MentorPair
from tst.sim.people.relationships import pair_key, relationship_start
from tst.sim.state import GameState, from_all

if TYPE_CHECKING:
    from tst.sim.actions.hiring import Outcome

TEMPERAMENT: Final = "temperament"
MENTORING: Final = "mentoring"


# --- Mentoring ------------------------------------------------------------------------------


def skill_family(role_key: str, data: GameData) -> str:
    """The group of the role's first primary skill (technical, business or leadership)."""
    role = data.role(role_key)
    first = role.primary[0] if role.primary else ""
    return next((s.group for s in data.skills if s.key == first), "")


def relationship_value(state: GameState, x: int, y: int, balance: Balance) -> float:
    """HIDDEN: the true relationship of two people, or its start value from their
    temperaments when the pair is not tracked (16.7)."""
    key = pair_key(x, y)
    for r in state.relationships_of(x):
        if r.key == key:
            return r.value
    tx = state.person(x).personality[TEMPERAMENT]
    ty = state.person(y).personality[TEMPERAMENT]
    return relationship_start(tx, ty, balance.relationships)


def pair_factor(mentoring_skill: float, rel: float, balance: Balance) -> float:
    """68.4: M_pair = 1 + gain x q x r for r >= 0, 1 + clash x r for r < 0."""
    m = balance.mentoring
    q = max(0.0, min(1.0, (mentoring_skill - m.q_mid) / m.q_span))
    r = max(-1.0, min(1.0, rel / m.r_span))
    return 1 + m.gain * q * r if r >= 0 else 1 + m.clash * r


def mentee_factor(state: GameState, mentee_id: int, balance: Balance) -> float:
    pair = state.careers.mentor_of(mentee_id)
    if pair is None:
        return 1.0
    mentor = state.person(pair.mentor_id)
    rel = relationship_value(state, mentee_id, pair.mentor_id, balance)
    return pair_factor(mentor.skills[MENTORING], rel, balance)


def mentor_load(state: GameState, balance: Balance) -> Mapping[int, float]:
    """Each mentor's own output factor, 1 - time_cost x mentees (68.4)."""
    out: dict[int, int] = {}
    for p in state.careers.mentors:
        out[p.mentor_id] = out.get(p.mentor_id, 0) + 1
    cost = balance.mentoring.time_cost
    return {k: max(0.0, 1 - cost * n) for k, n in out.items()}


def check_pair(
    state: GameState,
    company_id: int,
    mentee_id: int,
    mentor_id: int,
    balance: Balance,
    data: GameData,
) -> str | None:
    """Why the pair cannot be made, or None (68.4's rules)."""
    m = balance.mentoring
    mentee, mentor = state.employment_of(mentee_id), state.employment_of(mentor_id)
    if mentee_id == mentor_id:
        return "a person cannot mentor themselves"
    for e, what in ((mentee, "mentee"), (mentor, "mentor")):
        if e is None or e.company_id != company_id or e.status != "active":
            return f"the {what} is not one of the company's active people"
    assert mentee is not None and mentor is not None
    if mentee.level not in m.mentee_levels:
        return f"a mentee is {' or '.join(m.mentee_levels)}"
    if mentor.level not in m.mentor_levels:
        return f"a mentor is {', '.join(m.mentor_levels)}"
    if skill_family(mentee.role, data) != skill_family(mentor.role, data):
        return "a mentor and mentee share a skill family"
    if state.careers.mentor_of(mentee_id) is not None:
        return "they already have a mentor"
    if state.careers.mentor_of(mentor_id) is not None:
        return "a mentee cannot mentor"
    if len(state.careers.mentees_of(mentor_id)) >= m.max_mentees:
        return f"a mentor takes at most {m.max_mentees} mentees"
    return None


@dataclass(frozen=True, slots=True)
class AssignMentor:
    actor_id: int
    mentee_id: int
    mentor_id: int
    kind: Literal["assign_mentor"] = "assign_mentor"


@dataclass(frozen=True, slots=True)
class EndMentoring:
    actor_id: int
    mentee_id: int
    kind: Literal["end_mentoring"] = "end_mentoring"


ACTION_TYPES: Final[dict[str, type]] = {
    "assign_mentor": AssignMentor,
    "end_mentoring": EndMentoring,
}


def _with_pairs(state: GameState, pairs: list[MentorPair]) -> GameState:
    out = tuple(sorted(pairs, key=lambda p: p.mentee_id))
    return state.evolve(careers=replace(state.careers, mentors=out))


def apply_mentoring(
    state: GameState, action: AssignMentor | EndMentoring, balance: Balance, data: GameData
) -> Outcome:
    from tst.sim.actions.hiring import Outcome, acting_company, spend_energy

    company_id = acting_company(state, action.actor_id)
    pairs = list(state.careers.mentors)
    if isinstance(action, EndMentoring):
        pair = state.careers.mentor_of(action.mentee_id)
        if pair is None or pair.company_id != company_id:
            raise InvalidActionError("they have no mentor")
        state = spend_energy(state, action.actor_id, "end_mentoring", balance)
        return Outcome(_with_pairs(state, [p for p in pairs if p is not pair]))
    why = check_pair(state, company_id, action.mentee_id, action.mentor_id, balance, data)
    if why is not None:
        raise InvalidActionError(why)
    state = spend_energy(state, action.actor_id, "assign_mentor", balance)
    pair = MentorPair(action.mentee_id, action.mentor_id, company_id, state.turn)
    return Outcome(_with_pairs(state, [*pairs, pair]))


def lapse_pairs(state: GameState, balance: Balance, data: GameData) -> GameState:
    """Phase 8: a pair ends when either leaves or moves out of the levels (68.4)."""
    m = balance.mentoring
    kept = []
    for p in state.careers.mentors:
        mentee, mentor = state.employment_of(p.mentee_id), state.employment_of(p.mentor_id)
        if (
            mentee is not None
            and mentor is not None
            and mentee.company_id == p.company_id == mentor.company_id
            and mentee.status == "active"
            and mentor.status == "active"
            and mentee.level in m.mentee_levels
            and mentor.level in m.mentor_levels
        ):
            kept.append(p)
    if len(kept) == len(state.careers.mentors):
        return state
    return _with_pairs(state, kept)


# --- Chemistry ------------------------------------------------------------------------------


def unit_chemistry(state: GameState, members: tuple[int, ...], balance: Balance) -> float:
    """68.4: c = mean over the members' pairs of clamp(rel / span, -1, 1) x min(1, months
    together / settle_months); 0 for fewer than two members (HIDDEN)."""
    if len(members) < 2:
        return 0.0
    cfg = balance.chemistry
    inside = set(members)
    total, n = 0.0, len(members) * (len(members) - 1) // 2
    for r in state.relationships:
        if r.a in inside and r.b in inside:
            together = min(1.0, max(0, state.turn - r.since_turn) / cfg.settle_months)
            # money-exact: ratio (a relationship's value over its span, not money)
            total += max(-1.0, min(1.0, r.value / cfg.span)) * together
    return total / n


def chemistry_factors(
    state: GameState, company_id: int, balance: Balance, *, shown: bool = False
) -> Mapping[int | None, float]:
    """Each unit's output factor 1 + max_effect x c (the root's key is None), for a company
    whose people have relationships (the player's); none (every factor 1) for any other.
    `shown`: each relationship at the value its shown label stands for (`label_points`, 68.10;
    M71r-A: the API's estimates read no true value, 16.7)."""
    from tst.sim.org.rules import org_view
    from tst.sim.people.relationships import relationship_label

    if not state.company(company_id).is_player:
        return {}
    cfg = balance.chemistry

    def compute() -> dict[int | None, float]:
        view = org_view(state, company_id)
        sums: dict[int | None, float] = {}
        for r in state.relationships:
            if r.a not in view.unit_of or r.b not in view.unit_of:
                continue
            unit = view.unit_of[r.a]
            if view.unit_of[r.b] != unit:
                continue
            together = min(1.0, max(0, state.turn - r.since_turn) / cfg.settle_months)
            value = (
                cfg.label_points[relationship_label(r.value, balance.relationships)]
                if shown
                else r.value
            )
            # money-exact: ratio (a relationship's value over its span, not money)
            sums[unit] = sums.get(unit, 0.0) + max(-1.0, min(1.0, value / cfg.span)) * together
        out: dict[int | None, float] = {}
        for unit, members in view.members.items():
            n = len(members) * (len(members) - 1) // 2
            c = sums.get(unit, 0.0) / n if n else 0.0
            out[unit] = 1 + cfg.max_effect * c
        return out

    return from_all(
        (state.relationships, state.employments, state.units, state.holdings, state.people),
        (
            "m63_chemistry",
            company_id,
            state.turn,
            cfg.span,
            cfg.settle_months,
            cfg.max_effect,
            shown,
        ),
        compute,
    )
