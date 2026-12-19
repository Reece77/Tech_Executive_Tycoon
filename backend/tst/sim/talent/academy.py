"""Universities as the academy (docs/formulas.md 69.5, M70): partnerships and goodwill, each
April's class, summer internships, graduate places and the September intake.

Every step works from the pipeline's own records: a game with no partnership, intern or place
draws nothing here."""

from __future__ import annotations

from dataclasses import replace
from typing import Final

from simcore.kernel.money import times

from tst.sim.calendar import turn_to_ym, ym_to_turn
from tst.sim.data_models import Balance, GameData
from tst.sim.hiring.formulas import market_mid_cents
from tst.sim.hiring.models import PersonState
from tst.sim.ledger import CASH, RECRUITING, RESEARCH, LedgerEntry, ledger_line
from tst.sim.log import LogItem, inbox_item
from tst.sim.people.generator import generate_person
from tst.sim.people.models import Employment, role_ability
from tst.sim.people.reveal import apply_knowledge_action
from tst.sim.rng import RngFactory, text_key
from tst.sim.scale import ABILITY_MAX, ABILITY_MIN
from tst.sim.state import GameState, with_employment, with_person, with_person_state, with_reveal
from tst.sim.talent import draws
from tst.sim.talent import scouts as sc
from tst.sim.talent.config import University
from tst.sim.talent.models import Goodwill, Graduate, Partnership, Place, PoolEntry

MID_PRESTIGE: Final = 3  # tunable-exempt: the prestige 69.5's formulas are stated at
MORALE_MID: Final = 65  # tunable-exempt: an intern's morale term is (morale - 65) / 35 (69.5)
MORALE_SPAN: Final = 35  # tunable-exempt: as above
YEAR: Final = 12  # tunable-exempt: months in a year
JUNIOR: Final = "junior"  # tunable-exempt: the level a student, intern and graduate join at
INTRO: Final = "network_intro"  # §4: a careers partnership's first look narrows as an intro
INTERNSHIP: Final = "internship"  # the end reason of an internship's employment


def month_of(turn: int) -> int:
    return turn_to_ym(turn)[1]


def year_of(turn: int) -> int:
    return turn_to_ym(turn)[0]


def partnership_fee(university: University, kind: str, balance: Balance) -> int:
    """A year's fee in cents (69.5): the kind's fee x the prestige multiplier."""
    p = balance.talent.partnership
    base = p.research_cents if kind == "research" else p.careers_cents
    return times(base, p.prestige_fee[university.prestige])


def fee_entry(
    turn: int, company_id: int, university: University, kind: str, balance: Balance
) -> LedgerEntry:
    cents = partnership_fee(university, kind, balance)
    account = RESEARCH if kind == "research" else RECRUITING
    memo = f"{'Research grant' if kind == 'research' else 'Careers partnership'}: {university.name}"
    return LedgerEntry(
        turn, company_id, memo, (ledger_line(account, cents), ledger_line(CASH, -cents))
    )


def sorted_partnerships(items: list[Partnership]) -> tuple[Partnership, ...]:
    return tuple(sorted(items, key=lambda p: (p.company_id, p.university, p.kind)))


def careers_count(state: GameState, company_id: int) -> int:
    return sum(
        1 for p in state.talent.partnerships if p.company_id == company_id and p.kind == "careers"
    )


def intern_cap(state: GameState, company_id: int, balance: Balance) -> int:
    i = balance.talent.intern
    headcount = len(state.staff(company_id))
    return (
        i.cap_base
        + i.per_partnership * careers_count(state, company_id)
        + headcount // i.per_headcount
    )


def interns_this_summer(state: GameState, company_id: int) -> int:
    year = year_of(state.turn)
    return sum(
        1
        for x in state.talent.interns
        if x.company_id == company_id and year_of(x.start_turn) == year
    )


# --- The month's steps ---------------------------------------------------------------------


def fees_due(
    state: GameState, balance: Balance, data: GameData
) -> tuple[GameState, list[LedgerEntry]]:
    """Each anniversary's fee (69.5)."""
    unis = data.universities
    if unis is None or not state.talent.partnerships:
        return state, []
    entries: list[LedgerEntry] = []
    out = []
    for p in state.talent.partnerships:
        if p.due_turn <= state.turn:
            entries.append(
                fee_entry(state.turn, p.company_id, unis.require(p.university), p.kind, balance)
            )
            p = replace(p, due_turn=p.due_turn + YEAR)
        out.append(p)
    return sc.with_talent(state, replace(state.talent, partnerships=tuple(out))), entries


def goodwill_month(state: GameState, balance: Balance) -> GameState:
    """Goodwill (69.5): + goodwill_per_year / 12 a month for a research grant, then the decay."""
    t = state.talent
    if not t.goodwill and not any(p.kind == "research" for p in t.partnerships):
        return state
    pb = balance.talent.partnership
    values = {(g.company_id, g.university): g.value for g in t.goodwill}
    for p in t.partnerships:
        if p.kind == "research":
            key = (p.company_id, p.university)
            values[key] = values.get(key, 0.0) + pb.goodwill_per_year / YEAR
    decay = 1 - pb.goodwill_decay / YEAR
    goodwill = tuple(
        Goodwill(c, u, min(100.0, max(0.0, v * decay))) for (c, u), v in sorted(values.items())
    )
    return sc.with_talent(state, replace(t, goodwill=goodwill))


def _family_weights(university: University) -> list[tuple[str, float]]:
    return [(fam, float(s) * float(s)) for fam, s in university.strengths.items()]


def _draw_family(gen: object, university: University) -> str:
    weights = _family_weights(university)
    total = sum(w for _, w in weights)
    u = float(gen.random()) * total  # type: ignore[attr-defined]
    for fam, w in weights:
        u -= w
        if u < 0:
            return fam
    return weights[-1][0]


def class_month(
    state: GameState, rng: RngFactory, balance: Balance, data: GameData
) -> tuple[GameState, list[LogItem]]:
    """Each April's class (69.5) for every careers partnership, into the pool."""
    ub = balance.talent.university
    unis = data.universities
    if unis is None or month_of(state.turn) != ub.class_month:
        return state, []
    logs: list[LogItem] = []
    careers = [p for p in state.talent.partnerships if p.kind == "careers"]
    seen: set[tuple[int, str]] = set()
    for p in careers:
        if (p.company_id, p.university) in seen:
            continue
        seen.add((p.company_id, p.university))
        university = unis.require(p.university)
        state, n = _class(state, p.company_id, university, rng, balance, data)
        if n:
            logs.append(
                inbox_item(
                    state.turn,
                    p.company_id,
                    "university_class",
                    link_kind="universities",
                    university=university.name,
                    count=n,
                )
            )
    return state, logs


def _class(
    state: GameState,
    company_id: int,
    university: University,
    rng: RngFactory,
    balance: Balance,
    data: GameData,
) -> tuple[GameState, int]:
    ub = balance.talent.university
    gen = draws.gen(rng, state.turn, draws.CLASS, text_key(university.key), year_of(state.turn))
    size = max(0, round(university.class_size * ub.size_mult))
    finals = round(size * ub.final_share)
    groups = sc.skill_groups(data)
    entries = list(state.talent.pool)
    room = balance.talent.pool.cap - sum(1 for e in entries if e.company_id == company_id)
    made = 0
    for i in range(size):
        family = _draw_family(gen, university)
        roles = sc.family_roles(family, data)
        role = roles[int(gen.integers(len(roles)))]
        pid, ids = state.next_ids.take("person")
        state = state.evolve(next_ids=ids)
        person = generate_person(
            gen, data, balance, state.turn, role, JUNIOR, university.region, person_id=pid
        )
        lift = ub.strength_skill * (university.strengths[family] - MID_PRESTIGE)
        skills = person.skills.updated(
            {k: person.skills[k] + lift for k, g in groups.items() if g == family}
        )
        ca = role_ability(skills, role)
        mean = ub.pa_base + ub.pa_per_prestige * (university.prestige - MID_PRESTIGE)
        pa = min(
            ABILITY_MAX, max(ABILITY_MIN, max(ca + ub.min_gap, float(gen.normal(mean, ub.pa_sd))))
        )
        if i >= room:  # a full pool still draws the class, so later draws never shift
            continue
        person = replace(person, skills=skills, potential_ability=pa)
        state = with_person(state, person)
        state = sc.know(state, company_id, person, rng, balance, data)
        reveal = state.reveal(company_id, pid)
        if reveal is not None:
            reveal = apply_knowledge_action(
                reveal,
                INTRO,
                ub.intro_judgement,
                balance,
                turn=state.turn,
                skill_keys=frozenset(data.skill_keys),
            )
            state = with_reveal(state, reveal)
        source = "graduate" if i < finals else "student"
        entries.append(
            PoolEntry(company_id, pid, state.turn, source, university=university.key)  # type: ignore[arg-type]
        )
        made += 1
    if made:
        state = sc.with_talent(state, replace(state.talent, pool=sc.sorted_pool(entries)))
    return state, made


def interns_month(
    state: GameState, balance: Balance, data: GameData
) -> tuple[GameState, list[LogItem]]:
    """June: interns join as juniors; their last month: the internship ends (69.5)."""
    if not state.talent.interns:
        return state, []
    ib = balance.talent.intern
    logs: list[LogItem] = []
    for intern in state.talent.interns:
        person = state.person(intern.person_id)
        if intern.start_turn == state.turn and state.employment_of(person.id) is None:
            emp_id, ids = state.next_ids.take("employment")
            state = state.evolve(next_ids=ids)
            state = with_employment(
                state,
                Employment(
                    id=emp_id,
                    person_id=person.id,
                    company_id=intern.company_id,
                    role=person.role or "",
                    level=JUNIOR,
                    salary_cents=ib.pay_cents * YEAR,
                    equity_bp=0,
                    start_turn=state.turn,
                    end_turn=None,
                    status="active",
                ),
            )
            state = with_person_state(
                state, PersonState(person_id=person.id, morale=balance.morale.new_hire)
            )
            state = _drop_entry(state, intern.company_id, person.id)
            logs.append(
                inbox_item(
                    state.turn,
                    intern.company_id,
                    "intern_joined",
                    link_kind="person",
                    link_id=person.id,
                    name=f"{person.first_name} {person.last_name}",
                )
            )
        elif intern.end_turn == state.turn:
            e = state.employment_of(person.id)
            if e is not None and e.company_id == intern.company_id and e.status != "ended":
                state = with_employment(
                    state, replace(e, status="ended", end_turn=state.turn, end_reason=INTERNSHIP)
                )
    # Interns whose summer is over and who hold no place leave the records (and the game).
    done = [
        x
        for x in state.talent.interns
        if x.end_turn < state.turn and _place_of(state, x.person_id) is None
    ]
    if done:
        gone = {x.person_id for x in done}
        state = sc.with_talent(
            state,
            replace(
                state.talent,
                interns=tuple(x for x in state.talent.interns if x.person_id not in gone),
            ),
        )
        from tst.sim.talent.pool import drop_people

        state = drop_people(state, gone)
    return state, logs


def _place_of(state: GameState, person_id: int) -> Place | None:
    for p in state.talent.places:
        if p.person_id == person_id and p.status != "declined":
            return p
    return None


def _drop_entry(state: GameState, company_id: int, person_id: int) -> GameState:
    pool = tuple(
        e
        for e in state.talent.pool
        if not (e.company_id == company_id and e.person_id == person_id)
    )
    return sc.with_talent(state, replace(state.talent, pool=pool))


def accept_chance(state: GameState, place: Place, balance: Balance, data: GameData) -> float:
    """p (69.5): reputation, goodwill and prestige, and an intern's summer."""
    ab = balance.talent.accept
    person = state.person(place.person_id)
    rep = sc.reputation_value(state, place.company_id, person.region, balance)
    p = ab.base + ab.reputation * (rep - sc.REP_MID) / sc.REP_MID
    if place.university is not None and data.universities is not None:
        g = state.talent.goodwill_of(place.company_id, place.university)
        p += ab.goodwill * g / 100
        p -= ab.prestige * (data.universities.require(place.university).prestige - MID_PRESTIGE)
    if place.intern:
        ps = state.person_state(person.id)
        morale = ps.morale if ps.morale is not None else balance.morale.new_hire
        p += ab.morale * (morale - MORALE_MID) / MORALE_SPAN
        if state.careers.mentor_of(person.id) is not None:
            p += ab.mentor
        if _launched_this_summer(state, place, balance):
            p += ab.project
    return min(ab.ceiling, max(ab.floor, p))


def _launched_this_summer(state: GameState, place: Place, balance: Balance) -> bool:
    e = state.employment_of(place.person_id)
    if e is None or e.unit_id is None:
        return False
    unit = state.unit(e.unit_id)
    product = state.product(unit.product_id) if unit is not None and unit.product_id else None
    if product is None:
        return False
    launched = product.launched_turn
    start = ym_to_turn(year_of(state.turn), balance.talent.intern.start_month)
    return launched is not None and start <= launched <= state.turn


def places_month(
    state: GameState, rng: RngFactory, balance: Balance, data: GameData
) -> tuple[GameState, list[LogItem]]:
    """This month's offered places are answered (stream key (3, company, person, month))."""
    pending = [
        p for p in state.talent.places if p.status == "pending" and p.offered_turn == state.turn
    ]
    if not pending:
        return state, []
    logs: list[LogItem] = []
    answers: dict[int, Place] = {}
    for place in pending:
        gen = draws.gen(rng, state.turn, draws.PLACE, place.company_id, place.person_id, state.turn)
        p = accept_chance(state, place, balance, data)
        accepted = float(gen.random()) < p
        answers[place.person_id] = replace(place, status="accepted" if accepted else "declined")
        person = state.person(place.person_id)
        logs.append(
            inbox_item(
                state.turn,
                place.company_id,
                "place_accepted" if accepted else "place_declined",
                link_kind="universities",
                name=f"{person.first_name} {person.last_name}",
            )
        )
    places = tuple(answers.get(p.person_id, p) for p in state.talent.places)
    return sc.with_talent(state, replace(state.talent, places=places)), logs


def intake(state: GameState, balance: Balance, data: GameData) -> tuple[GameState, list[LogItem]]:
    """September (69.5): each accepted place joins as a junior and becomes an own graduate."""
    if month_of(state.turn) != balance.talent.intake_month or not state.talent.places:
        return state, []
    logs: list[LogItem] = []
    joining = [
        p for p in state.talent.places if p.status == "accepted" and p.join_turn == state.turn
    ]
    keep = [p for p in state.talent.places if p.join_turn > state.turn and p.status != "declined"]
    graduates = list(state.talent.graduates)
    for place in joining:
        person = state.person(place.person_id)
        e_old = state.employment_of(person.id)
        if e_old is not None and e_old.status != "ended":
            continue  # they took another job in the meantime (a rival signed them)
        role = data.role(person.role or "")
        salary = market_mid_cents(
            role.salary_band_mid_cents[JUNIOR], data.region(person.region).salary_multiplier_bp
        )
        emp_id, ids = state.next_ids.take("employment")
        state = state.evolve(next_ids=ids)
        state = with_employment(
            state,
            Employment(
                id=emp_id,
                person_id=person.id,
                company_id=place.company_id,
                role=role.key,
                level=JUNIOR,
                salary_cents=salary,
                equity_bp=0,
                start_turn=state.turn,
                end_turn=None,
                status="active",
            ),
        )
        ps = state.person_state(person.id)
        state = with_person_state(
            state,
            replace(ps, morale=balance.morale.new_hire) if ps.morale is None else ps,
        )
        state = _drop_entry(state, place.company_id, person.id)
        graduates.append(
            Graduate(
                place.company_id,
                person.id,
                place.university,
                state.turn,
                ca_mark=role_ability(person.skills, role),
                mark_turn=state.turn,
            )
        )
        logs.append(
            inbox_item(
                state.turn,
                place.company_id,
                "graduate_joined",
                link_kind="person",
                link_id=person.id,
                name=f"{person.first_name} {person.last_name}",
            )
        )
    interns = tuple(
        x for x in state.talent.interns if x.person_id not in {p.person_id for p in joining}
    )
    state = sc.with_talent(
        state,
        replace(
            state.talent,
            places=tuple(keep),
            interns=interns,
            graduates=tuple(sorted(graduates, key=lambda g: g.person_id)),
        ),
    )
    return state, logs


def graduates_month(state: GameState) -> GameState:
    """Own graduates leave the records when they leave the company."""
    if not state.talent.graduates:
        return state
    kept = []
    for g in state.talent.graduates:
        e = state.employment_of(g.person_id)
        if e is not None and e.company_id == g.company_id and e.status != "ended":
            kept.append(g)
    if len(kept) == len(state.talent.graduates):
        return state
    return sc.with_talent(state, replace(state.talent, graduates=tuple(kept)))


def academy_month(
    state: GameState, rng: RngFactory, balance: Balance, data: GameData
) -> tuple[GameState, list[LedgerEntry], list[LogItem]]:
    state, entries = fees_due(state, balance, data)
    state = goodwill_month(state, balance)
    state, logs = class_month(state, rng, balance, data)
    state, more = interns_month(state, balance, data)
    logs += more
    state, more = places_month(state, rng, balance, data)
    logs += more
    state, more = intake(state, balance, data)
    logs += more
    state = graduates_month(state)
    return state, entries, logs
