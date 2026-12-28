"""Scouts, finds, the talent pool and reports (docs/formulas.md 69.1-69.3, M70).

A scout is an employee in the `talent_scout` role assigned to a region (and optionally a skill
family). Each month they find people (stream `talent`, key `(1, scout id, month)`), who enter
the company's pool with a stranger's ranges; a shortlisted person the scout watches gets a
report whose ranges narrow by §4's model and carry the scout's hidden bias (key
`(0, scout id, person id)`). A report's range is §4's around `true + bias`, so the true value
need not be inside it."""

from __future__ import annotations

from dataclasses import replace
from typing import Final

import numpy as np

from tst.sim.data_models import Balance, GameData, Role
from tst.sim.people.formulas import displayed_range, pa_scout_factor, scout_factor
from tst.sim.people.generator import generate_person
from tst.sim.people.models import PA_KEY, Person, RevealRecord
from tst.sim.people.reveal import new_reveal_state, revealed_range
from tst.sim.rng import RngFactory
from tst.sim.scale import ABILITY_MAX, ABILITY_MIN, ATTR_MAX, ATTR_MIN
from tst.sim.state import GameState, with_person, with_reveal
from tst.sim.talent import draws
from tst.sim.talent.config import FAMILIES
from tst.sim.talent.models import Assignment, PoolEntry, Report, TalentState

SCOUT_ROLE: Final = "talent_scout"
JUDGEMENT: Final = "judgment_of_talent"
NETWORK: Final = "recruiting"
LOYALTY: Final = "loyalty"
MID_SKILL: Final = 10  # tunable-exempt: the skill a find rate is stated at (69.2)
REP_MID: Final = 50  # tunable-exempt: employer reputation's midpoint, 0-100 (69.4)
FIND_LEVELS: Final = ("junior", "mid", "senior")  # a rival's employees a scout can find
OFFSET_LOW: Final = -0.5  # tunable-exempt: centre offset o ~ Uniform(-0.5, 0.5), as §4
OFFSET_HIGH: Final = 0.5  # tunable-exempt: as §4
PERCENT: Final = 100


# --- Families ---------------------------------------------------------------------------------


def skill_groups(data: GameData) -> dict[str, str]:
    """Skill key -> its family (skills.yaml group)."""
    return {s.key: s.group for s in data.skills}


def role_family(role: Role, data: GameData) -> str:
    """The family of a role's first primary skill (as M63's mentoring, 68.4)."""
    groups = skill_groups(data)
    return groups.get(role.primary[0], "") if role.primary else ""


def family_roles(family: str | None, data: GameData) -> tuple[Role, ...]:
    """Hireable roles of a family (every hireable role without one), in roles.yaml order."""
    roles = tuple(r for r in data.roles if r.key != SCOUT_ROLE)
    if family is None:
        return roles
    return tuple(r for r in roles if role_family(r, data) == family)


def specialism(state: GameState, company_id: int, scout_id: int, data: GameData) -> str:
    """The family whose skills have the highest mean displayed midpoint the company sees of the
    scout (69.1); ties go to the family listed first. Displayed values only."""
    person = state.person(scout_id)
    reveal = state.reveal(company_id, scout_id)
    groups = skill_groups(data)
    best, best_mean = FAMILIES[0], -1.0
    for family in FAMILIES:
        keys = [k for k in data.skill_keys if groups.get(k) == family]
        if not keys:
            continue
        if reveal is None:
            mean = 0.0
        else:
            mean = sum(sum(revealed_range(person, reveal, k)) / 2 for k in keys) / len(keys)
        if mean > best_mean:
            best, best_mean = family, mean
    return best


# --- Reports (69.3) -------------------------------------------------------------------------


def bias_weight(judgement: float, balance: Balance) -> float:
    b = balance.talent.bias
    return min(1.0, max(0.0, (b.free_from - judgement) / (b.free_from - 1)))


def new_report(
    state: GameState,
    rng: RngFactory,
    scout: Person,
    person: Person,
    company_id: int,
    balance: Balance,
    data: GameData,
) -> Report:
    """A scout's first report on a person: a stranger's half-widths, the bias and one centre
    offset a range, drawn once (stream `talent`, key `(0, scout id, person id)`)."""
    gen = draws.gen(rng, state.turn, draws.BIAS, scout.id, person.id)
    z = gen.standard_normal(2).tolist()
    keys = [*data.skill_keys, PA_KEY]
    offsets: list[float] = gen.uniform(OFFSET_LOW, OFFSET_HIGH, size=len(keys)).tolist()
    w = bias_weight(scout.skills[JUDGEMENT], balance)
    b = balance.talent.bias
    initial = balance.reveal.initial_hw
    attrs = tuple(
        (k, RevealRecord(initial.pa if k == PA_KEY else initial.skill, o, state.turn))
        for k, o in zip(keys, offsets, strict=True)
    )
    return Report(
        scout_id=scout.id,
        person_id=person.id,
        company_id=company_id,
        created_turn=state.turn,
        months=0,
        attributes=attrs,
        bias_pa=float(z[0]) * b.pa_sd * w,
        bias_skill=float(z[1]) * b.skill_sd * w,
    )


def watch_factor(
    key: str, judgement: float, spec: str, groups: dict[str, str], balance: Balance
) -> float:
    """1 - strength x m x scout factor: one watched month's share of a half-width kept."""
    w = balance.talent.watch
    if key == PA_KEY:
        sf = pa_scout_factor(judgement, balance.reveal)
        m = w.potential
    else:
        sf = scout_factor(judgement, balance.reveal)
        m = w.specialism if groups.get(key) == spec else w.other
    return 1 - w.strength * m * sf


def watch_month(
    report: Report, judgement: float, spec: str, turn: int, balance: Balance, data: GameData
) -> Report:
    """One watched month (69.3): every range narrows; offsets and the bias never change."""
    groups = skill_groups(data)
    attrs = tuple(
        (k, RevealRecord(r.hw * watch_factor(k, judgement, spec, groups, balance), r.offset, turn))
        for k, r in report.attributes
    )
    return replace(report, attributes=attrs, months=report.months + 1)


def shown_hw(report: Report, key: str, balance: Balance) -> float:
    """The half-width a report is read with (69.3, M75): the stored one, never below the
    minimum, so a report never becomes exact. The stored one is left as it is."""
    r = balance.talent.report
    return max(report.record(key).hw, r.min_hw_pa if key == PA_KEY else r.min_hw_skill)


def report_range(person: Person, report: Report, key: str, balance: Balance) -> tuple[int, int]:
    """The range a report shows (69.3): §4's around the true value plus the bias, never exact."""
    if key == PA_KEY:
        centre, lo, hi = person.potential_ability + report.bias_pa, ABILITY_MIN, ABILITY_MAX
    else:
        centre, lo, hi = person.skills[key] + report.bias_skill, ATTR_MIN, ATTR_MAX
    centre = min(hi, max(lo, centre))
    return displayed_range(
        centre, shown_hw(report, key, balance), report.record(key).offset, lo, hi
    )


def confidence(report: Report, balance: Balance) -> int:
    """What the scout believes, in whole percent: 1 - hw_pa / a stranger's (never the bias),
    at the half-width shown, so it stays below 100 (M75)."""
    hw = shown_hw(report, PA_KEY, balance)
    return round(PERCENT * max(0.0, 1 - hw / balance.reveal.initial_hw.pa))


def recommendation(person: Person, report: Report, balance: Balance) -> str:
    """The report's one line (69.3), templated from its potential midpoint and confidence."""
    r = balance.talent.report
    lo, hi = report_range(person, report, PA_KEY, balance)
    mid = (lo + hi) / 2
    if mid >= r.star:
        line = "A future star"
    elif mid >= r.approach:
        line = "Worth an approach"
    elif mid >= r.solid:
        line = "A solid hire"
    else:
        line = "Not one for us"
    if confidence(report, balance) < round(PERCENT * r.early):
        line += ", on an early look"
    return line


def content_where_they_are(
    state: GameState, company_id: int, person: Person, balance: Balance
) -> bool:
    """A rival's employee the company sees as loyal (displayed loyalty midpoint, 69.3)."""
    reveal = state.reveal(company_id, person.id)
    if reveal is None:
        return False
    lo, hi = revealed_range(person, reveal, LOYALTY)
    return (lo + hi) / 2 >= balance.talent.report.content_loyalty


def report_mid_pa(person: Person, report: Report, balance: Balance) -> float:
    lo, hi = report_range(person, report, PA_KEY, balance)
    return (lo + hi) / 2


# --- The pool (69.2) --------------------------------------------------------------------------


def with_talent(state: GameState, talent: TalentState) -> GameState:
    return state.evolve(talent=talent)


def sorted_pool(entries: list[PoolEntry]) -> tuple[PoolEntry, ...]:
    return tuple(sorted(entries, key=lambda e: (e.company_id, e.person_id)))


def sorted_reports(reports: list[Report]) -> tuple[Report, ...]:
    return tuple(sorted(reports, key=lambda r: (r.scout_id, r.person_id)))


def sorted_assignments(items: list[Assignment]) -> tuple[Assignment, ...]:
    return tuple(sorted(items, key=lambda a: a.scout_id))


def know(
    state: GameState,
    company_id: int,
    person: Person,
    rng: RngFactory,
    balance: Balance,
    data: GameData,
) -> GameState:
    """The company's own knowledge record of a stranger, if it has none (§4)."""
    if state.reveal(company_id, person.id) is not None:
        return state
    reveal = new_reveal_state(
        observer_company_id=company_id,
        person=person,
        turn=state.turn,
        rng=rng,
        data=data,
        balance=balance,
    )
    return with_reveal(state, reveal)


def reputation_value(state: GameState, company_id: int, region: str, balance: Balance) -> float:
    rec = state.talent.reputation_of(company_id, region)
    return balance.talent.reputation.start if rec is None else rec.value


def best_look(
    gen: np.random.Generator,
    scout: Person,
    role: Role,
    level: str,
    region: str,
    person_id: int,
    turn: int,
    balance: Balance,
    data: GameData,
) -> Person:
    """69.2: a generated find is the best of `talent.find.looks` people of the role and level,
    by the scout's read: true potential plus `N(0, talent.bias.pa_sd x w(j))`, drawn after each
    person (ties keep the first). A good scout brings in a gem; a weak one, whoever looked best
    to them. One look draws nothing more than the person."""
    looks = balance.talent.find.looks
    sd = balance.talent.bias.pa_sd * bias_weight(scout.skills[JUDGEMENT], balance)
    best: Person | None = None
    best_read = 0.0
    for _ in range(looks):
        person = generate_person(gen, data, balance, turn, role, level, region, person_id=person_id)
        if looks == 1:
            return person
        read = person.potential_ability + float(gen.normal(0.0, sd))
        if best is None or read > best_read:
            best, best_read = person, read
    assert best is not None
    return best


def find_rate(network: float, reputation: float, balance: Balance) -> float:
    """lambda (69.2)."""
    f = balance.talent.find
    base = max(0.0, f.base + f.per_network * (network - MID_SKILL) / MID_SKILL)
    return base * (1 + f.reputation * (reputation - REP_MID) / REP_MID)


def _rivals_people(
    state: GameState, assignment: Assignment, taken: set[int], data: GameData
) -> list[int]:
    """A rival's active employees in the region at junior to senior level, in the family."""
    out = []
    rivals = {c.id for c in state.companies if c.is_rival and c.alive}
    for e in state.employments:
        if (
            e.status != "active"
            or e.company_id not in rivals
            or e.level not in FIND_LEVELS
            or e.person_id in taken
        ):
            continue
        if assignment.family is not None:
            role = next((r for r in data.roles if r.key == e.role), None)
            if role is None or role_family(role, data) != assignment.family:
                continue
        if state.person(e.person_id).region != assignment.region:
            continue
        out.append(e.person_id)
    return sorted(out)


def _pick_level(gen: np.random.Generator, balance: Balance) -> str:
    levels = balance.talent.find.levels
    total = sum(levels.values())
    u = float(gen.random()) * total
    for level, weight in levels.items():
        u -= weight
        if u < 0:
            return level
    return next(reversed(levels))


def scout_finds(
    state: GameState,
    assignment: Assignment,
    rng: RngFactory,
    balance: Balance,
    data: GameData,
) -> tuple[GameState, int]:
    """One scout's month of finds (69.2): the count, then each find's source and person."""
    t = balance.talent
    company_id = assignment.company_id
    pool = [e for e in state.talent.pool if e.company_id == company_id]
    room = t.pool.cap - len(pool)
    if room <= 0:
        return state, 0
    scout = state.person(assignment.scout_id)
    gen = draws.gen(rng, state.turn, draws.FINDS, scout.id)
    rep = reputation_value(state, company_id, assignment.region, balance)
    lam = find_rate(scout.skills[NETWORK], rep, balance)
    count = min(room, int(gen.poisson(lam)))
    taken = {e.person_id for e in pool} | {e.person_id for e in state.staff(company_id)}
    entries = list(state.talent.pool)
    found = 0
    for _ in range(count):
        rival_pick = float(gen.random()) < t.find.rival_share
        people = _rivals_people(state, assignment, taken, data) if rival_pick else []
        if people:
            pid = people[int(gen.integers(len(people)))]
            person = state.person(pid)
            source = "rival"
        else:
            roles = family_roles(assignment.family, data)
            role = roles[int(gen.integers(len(roles)))]
            level = _pick_level(gen, balance)
            pid, ids = state.next_ids.take("person")
            state = state.evolve(next_ids=ids)
            person = best_look(
                gen, scout, role, level, assignment.region, pid, state.turn, balance, data
            )
            state = with_person(state, person)
            source = "freelancer"
        state = know(state, company_id, person, rng, balance, data)
        taken.add(pid)
        entries.append(
            PoolEntry(company_id, pid, state.turn, source, scout_id=scout.id)  # type: ignore[arg-type]
        )
        found += 1
    if found:
        state = with_talent(state, replace(state.talent, pool=sorted_pool(entries)))
    return state, found
