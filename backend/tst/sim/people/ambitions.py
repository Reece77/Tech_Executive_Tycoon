"""Ambitions and their progress (docs/formulas.md 68.1-68.3, M63).

Pure: the draw takes its generator from stream `careers` (78), key `(0, person id)` at turn 0,
so a person's ambitions are the same whenever they are first needed (a stored record, a
candidate, a rival's person in a contract talk). Ambitions are HIDDEN: the API shows only the
wishes a person has stated (68.2).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Final

import numpy as np

from tst.sim.data_models import Balance, GameData
from tst.sim.people.careers import CareerRecord, CareersState
from tst.sim.people.careers_config import AMBITIONS, AmbitionsBalance
from tst.sim.people.models import Employment, Person
from tst.sim.rng import RngFactory
from tst.sim.scale import ATTR_MAX
from tst.sim.state import GameState

DRAW_TURN: Final = 0  # tunable-exempt: 68.1 draws ambitions at turn 0, whenever first needed
AMBITION_FAMILY: Final = 0  # tunable-exempt: the stream key's family for the draw
DECISION_FAMILY: Final = 1  # tunable-exempt: (1, person id, month, kind) reactions, decisions
APPROACH_FAMILY: Final = 2  # tunable-exempt: (2, rival id, person id, month) told or not
STATED_KIND: Final = 0  # tunable-exempt: decision kinds under DECISION_FAMILY
REQUEST_KIND: Final = 1  # tunable-exempt
REACTION_KIND: Final = 2  # tunable-exempt
MID_TRAIT: Final = (ATTR_MAX + 1) / 2  # 10.5
TRAIT_SPAN: Final = (ATTR_MAX - 1) / 2  # 9.5
YEAR: Final = 12  # tunable-exempt: months in a year


def career_gen(rng: RngFactory, turn: int, *key: int) -> np.random.Generator:
    """The one call site of stream `careers` (ADR-0013, formulas.md 68)."""
    return rng.stream(turn, "careers", *key)


def stage(age: int, cfg: AmbitionsBalance) -> str:
    if age < cfg.early_below:
        return "early"
    return "late" if age >= cfg.late_from else "mid"


def weights(person: Person, age: int, cfg: AmbitionsBalance) -> list[float]:
    """68.1: each kind's weight from its base, the career stage and the true personality."""
    traits = person.personality.as_dict()
    st = cfg.stage[stage(age, cfg)]
    out = []
    for kind in AMBITIONS:
        w = cfg.base[kind] * st.get(kind, 1.0)
        for trait, slope in cfg.trait.get(kind, {}).items():
            w *= 1 + slope * (traits.get(trait, MID_TRAIT) - MID_TRAIT) / TRAIT_SPAN
        out.append(max(cfg.floor, w))
    return out


def _pick(ws: list[float], u: float, allowed: list[int]) -> int:
    total = sum(ws[i] for i in allowed)
    target = u * total
    acc = 0.0
    for i in allowed:
        acc += ws[i]
        if target < acc:
            return i
    return allowed[-1]


def draw_ambitions(
    person: Person, age: int, rng: RngFactory, cfg: AmbitionsBalance
) -> tuple[str, ...]:
    """68.1: one or two ambitions, first the stronger pick."""
    gen = career_gen(rng, DRAW_TURN, AMBITION_FAMILY, person.id)
    u0, u1, u2 = (float(x) for x in gen.random(3))  # tunable-exempt: three uniforms
    ws = weights(person, age, cfg)
    every = list(range(len(AMBITIONS)))
    first = _pick(ws, u1, every)
    if u0 >= cfg.second_chance:
        return (AMBITIONS[first],)
    second = _pick(ws, u2, [i for i in every if i != first])
    return (AMBITIONS[first], AMBITIONS[second])


def ambitions_of(
    state: GameState, person_id: int, rng: RngFactory, balance: Balance
) -> tuple[str, ...]:
    """HIDDEN. Stored ambitions, else the pure draw at today's age (a candidate, a rival's)."""
    record = state.careers.record(person_id)
    if record is not None:
        return record.ambitions
    person = state.person(person_id)
    return draw_ambitions(person, person.age(state.turn), rng, balance.careers.ambitions)


# --- 68.3: progress ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Facts:
    """What an ambition's satisfaction reads, from the engine's state this month."""

    months_at_level: int
    pay_ratio: float
    raised_lately: bool
    months_since_launch: int
    leads_or_remote: bool
    remote: bool
    crowded: bool
    has_mentor: bool
    ca_change: float  # since the mark
    months_since_mark: int
    runway_term: float


def _clamp1(v: float) -> float:
    return max(-1.0, min(1.0, v))


def satisfaction(kind: str, f: Facts, balance: Balance) -> float:
    """s_k in [-1, 1] (68.3's table)."""
    p = balance.careers.progress
    match kind:
        case "title":
            return _clamp1(1 - f.months_at_level / p.title_months)
        case "money":
            s = (f.pay_ratio - 1) / p.money_span + (p.raise_bonus if f.raised_lately else 0.0)
            return _clamp1(s)
        case "impact":
            return _clamp1(1 - f.months_since_launch / p.impact_months)
        case "autonomy":
            return 1.0 if f.leads_or_remote else p.autonomy_default
        case "learning":
            if f.has_mentor:
                return 1.0
            if f.months_since_mark < p.learning_min_months:
                return 0.0
            yearly = f.ca_change * YEAR / max(f.months_since_mark, p.learning_min_months)
            return _clamp1(2 * yearly / p.learning_span - 1)
        case "stability":
            return p.stable if f.runway_term >= 0 else -1.0
        case "family_time":
            if f.remote:
                return 1.0
            return _clamp1(p.family_default - (p.family_crowded if f.crowded else 0.0))
    return 0.0


def ambition_term(ambitions: tuple[str, ...], f: Facts, balance: Balance) -> tuple[float, str]:
    """W_amb (68.3) and the ambition that moves it most (a morale reason's key, "" for none)."""
    m = balance.careers.morale
    parts = [
        (m.points * (1.0 if i == 0 else m.second_weight) * satisfaction(k, f, balance), k)
        for i, k in enumerate(ambitions[:2])
    ]
    total = max(-m.cap, min(m.cap, sum(v for v, _ in parts)))
    if not parts or total == 0:
        return 0.0, ""
    sign = 1 if total > 0 else -1
    key = max(parts, key=lambda vk: sign * vk[0])[1]
    return total, key


def leads_unit(state: GameState, person_id: int, company_id: int) -> bool:
    return any(u.leader_id == person_id for u in state.active_units(company_id))


def facts_for(
    state: GameState,
    record: CareerRecord,
    employment: Employment,
    *,
    pay_ratio: float,
    runway_term: float,
    remote: bool,
    crowded: bool,
    data: GameData,
) -> Facts:
    from tst.sim.people.models import current_ability

    turn = state.turn
    last_raise = employment.last_raise_turn
    person = state.person(record.person_id)
    return Facts(
        months_at_level=turn - record.level_since,
        pay_ratio=pay_ratio,
        raised_lately=last_raise is not None and turn - last_raise < YEAR,
        months_since_launch=turn
        - (record.joined_turn if record.last_launch_turn is None else record.last_launch_turn),
        leads_or_remote=remote or leads_unit(state, record.person_id, employment.company_id),
        remote=remote,
        crowded=crowded,
        has_mentor=state.careers.mentor_of(record.person_id) is not None,
        ca_change=current_ability(person, data) - record.ca_mark,
        months_since_mark=turn - record.mark_turn,
        runway_term=runway_term,
    )


def with_careers(state: GameState, careers: CareersState) -> GameState:
    return state.evolve(careers=careers)


def put_record(state: GameState, record: CareerRecord) -> GameState:
    records = {r.person_id: r for r in state.careers.records}
    records[record.person_id] = record
    out = tuple(records[k] for k in sorted(records))
    return with_careers(state, replace(state.careers, records=out))
