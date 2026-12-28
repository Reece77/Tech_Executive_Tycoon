"""The talent pipeline as the player sees it (docs/formulas.md 69.9, M70).

The only reader of `GameState.talent` for the API. It shows exactly: scouts' assignments;
the pool and shortlist with the company's own ranges (§4) and each scout's report as written
(its ranges, confidence, months and recommendation: a biased report shows its bias's effect,
never the bias); universities, partnerships, goodwill as a word, interns, places and own
graduates; employer reputation as a word; courses, budgets and training centres. Never a true
attribute or potential, a report's bias, a rival's shortlist, or an acceptance chance."""

from __future__ import annotations

from tst.api.schemas.people import AttributeOut, RangeOut
from tst.api.schemas.talent import (
    BudgetOut,
    CentreOut,
    CourseLevelOut,
    CourseOut,
    GraduateOut,
    InternOut,
    PlaceOut,
    ProspectOut,
    ReputationOut,
    ScoutReportOut,
    StaffOut,
    TalentScoutOut,
    TalentScreenOut,
    TrainingUnitOut,
    UniversityOut,
)
from tst.api.views import person_name, role_label
from tst.loader import LoadedData
from tst.sim.calendar import format_turn
from tst.sim.people.models import PA_KEY, Person
from tst.sim.people.reveal import revealed_range
from tst.sim.state import GameState
from tst.sim.talent import academy as ac
from tst.sim.talent import scouts as sc
from tst.sim.talent import training as tr
from tst.sim.talent.config import FAMILIES
from tst.sim.talent.models import Report
from tst.sim.talent.reputation import word

HAPPY = ", happy where they are"  # 69.3: a rival's employee the company sees as loyal


def _word(value: float, words: object) -> str:
    out = ""
    for w in words:  # type: ignore[attr-defined]
        if value >= w.at:
            out = w.word
    return out


def _university_name(key: str | None, data: LoadedData) -> str | None:
    unis = data.game_data.universities
    if key is None or unis is None:
        return None
    u = unis.get(key)
    return u.name if u is not None else None


def _attrs(
    person: Person, ranges: dict[str, tuple[int, int]], data: LoadedData
) -> list[AttributeOut]:
    return [
        AttributeOut(
            key=s.key,
            label=s.label,
            short_label=s.short_label,
            group=s.group,
            range=RangeOut(min=ranges[s.key][0], max=ranges[s.key][1]),
        )
        for s in data.game_data.skills
    ]


def _report_out(
    state: GameState, company_id: int, person: Person, report: Report, data: LoadedData
) -> ScoutReportOut:
    balance = data.balance
    scout = state.person(report.scout_id)
    line = sc.recommendation(person, report, balance)
    e = state.employment_of(person.id)
    if (
        e is not None
        and e.company_id != company_id
        and sc.content_where_they_are(state, company_id, person, balance)
    ):
        line += HAPPY
    ranges = {k: sc.report_range(person, report, k, balance) for k in data.game_data.skill_keys}
    lo, hi = sc.report_range(person, report, PA_KEY, balance)
    return ScoutReportOut(
        scout_id=scout.id,
        scout_name=person_name(scout),
        months=report.months,
        confidence=sc.confidence(report, balance),
        recommendation=line,
        potential=RangeOut(min=lo, max=hi),
        skills=_attrs(person, ranges, data),
    )


def _prospects(state: GameState, company_id: int, data: LoadedData) -> list[ProspectOut]:
    out = []
    for entry in state.talent.pool:
        if entry.company_id != company_id:
            continue
        person = state.person(entry.person_id)
        reveal = state.reveal(company_id, person.id)
        if reveal is None:
            continue
        e = state.employment_of(person.id)
        employer = (
            state.company(e.company_id).name
            if e is not None and e.company_id != company_id
            else None
        )
        role = e.role if e is not None else person.role
        level = e.level if e is not None else person.level
        ranges = {k: revealed_range(person, reveal, k) for k in data.game_data.skill_keys}
        lo, hi = revealed_range(person, reveal, PA_KEY)
        cand = state.candidate(person.id)
        reports = [
            _report_out(state, company_id, person, r, data)
            for r in state.talent.reports
            if r.person_id == person.id and r.company_id == company_id
        ]
        out.append(
            ProspectOut(
                person_id=person.id,
                name=person_name(person),
                age=person.age(state.turn),
                role=role,
                role_label=role_label(role, data),
                level=level,
                region=person.region,
                region_label=data.game_data.region(person.region).label,
                source=entry.source,
                university=entry.university,
                university_name=_university_name(entry.university, data),
                employer=employer,
                found_turn=entry.found_turn,
                found=format_turn(entry.found_turn),
                shortlisted=entry.shortlisted,
                approached=entry.approached_turn is not None,
                candidate=cand is not None
                and cand.company_id == company_id
                and cand.status == "open",
                watcher_id=entry.watcher_id,
                potential=RangeOut(min=lo, max=hi),
                skills=_attrs(person, ranges, data),
                reports=reports,
            )
        )
    return out


def _scouts(state: GameState, company_id: int, data: LoadedData) -> list[TalentScoutOut]:
    balance = data.balance
    out = []
    for e in sorted(state.staff(company_id), key=lambda e: e.person_id):
        if e.role != sc.SCOUT_ROLE or e.status != "active":
            continue
        a = state.talent.assignment(e.person_id)
        watching = sum(1 for p in state.talent.pool if p.watcher_id == e.person_id)
        out.append(
            TalentScoutOut(
                person_id=e.person_id,
                name=person_name(state.person(e.person_id)),
                region=a.region if a else None,
                region_label=data.game_data.region(a.region).label if a else None,
                family=a.family if a else None,
                specialism=a.specialism if a else None,
                watching=watching,
                watch_limit=balance.talent.scout.capacity,
                travel_cents=balance.talent.scout.travel_cents.get(a.region, 0) if a else 0,
            )
        )
    return out


def _universities(state: GameState, company_id: int, data: LoadedData) -> list[UniversityOut]:
    unis = data.game_data.universities
    if unis is None:
        return []
    balance = data.balance
    held = {(p.university, p.kind) for p in state.talent.partnerships if p.company_id == company_id}
    return [
        UniversityOut(
            key=u.key,
            name=u.name,
            country=u.country,
            region=u.region,
            region_label=data.game_data.region(u.region).label,
            prestige=u.prestige,
            strengths=dict(u.strengths),
            class_size=u.class_size,
            research=(u.key, "research") in held,
            careers=(u.key, "careers") in held,
            research_fee_cents=ac.partnership_fee(u, "research", balance),
            careers_fee_cents=ac.partnership_fee(u, "careers", balance),
            goodwill=_word(
                state.talent.goodwill_of(company_id, u.key),
                balance.talent.partnership.goodwill_words,
            ),
        )
        for u in unis.universities
    ]


def _staff(state: GameState, company_id: int, data: LoadedData) -> list[StaffOut]:
    training = {c.person_id for c in state.talent.courses}
    return [
        StaffOut(
            person_id=e.person_id,
            name=person_name(state.person(e.person_id)),
            role_label=role_label(e.role, data),
            scout=e.role == sc.SCOUT_ROLE,
            on_course=e.person_id in training,
        )
        for e in sorted(state.staff(company_id), key=lambda e: e.person_id)
        if e.status == "active"
    ]


def talent_out(state: GameState, data: LoadedData) -> TalentScreenOut:
    company_id = state.player.id
    balance = data.balance
    t = state.talent
    regions = [
        ReputationOut(
            region=r.key,
            region_label=r.label,
            word=word(sc.reputation_value(state, company_id, r.key, balance), balance),
        )
        for r in data.game_data.regions
    ]
    names = {
        p.id: person_name(p)
        for p in state.people
        if p.id in t.people() | {c.person_id for c in t.courses}
    }
    units = {u.id: u.name for u in state.units}
    owner = state.area_owner(company_id, tr.HIRING_AREA)
    kind = balance.talent.training.centre_kind
    return TalentScreenOut(
        turn=state.turn,
        month=format_turn(state.turn),
        families=list(FAMILIES),
        regions=regions,
        scouts=_scouts(state, company_id, data),
        prospects=_prospects(state, company_id, data),
        pool_cap=balance.talent.pool.cap,
        universities=_universities(state, company_id, data),
        interns=[
            InternOut(
                person_id=i.person_id,
                name=names.get(i.person_id, ""),
                university_name=_university_name(i.university, data),
                start_turn=i.start_turn,
                end_turn=i.end_turn,
                until=format_turn(i.end_turn),
                working=i.start_turn <= state.turn <= i.end_turn,
            )
            for i in t.interns
            if i.company_id == company_id
        ],
        intern_cap=ac.intern_cap(state, company_id, balance),
        interns_this_summer=ac.interns_this_summer(state, company_id),
        places=[
            PlaceOut(
                person_id=p.person_id,
                name=names.get(p.person_id, ""),
                university_name=_university_name(p.university, data),
                offered_turn=p.offered_turn,
                join_turn=p.join_turn,
                joins=format_turn(p.join_turn),
                status=p.status,
                intern=p.intern,
            )
            for p in t.places
            if p.company_id == company_id and p.status != "declined"
        ],
        graduates=[
            GraduateOut(
                person_id=g.person_id,
                name=names.get(g.person_id, ""),
                university_name=_university_name(g.university, data),
                joined_turn=g.joined_turn,
                joined=format_turn(g.joined_turn),
            )
            for g in t.graduates
            if g.company_id == company_id
        ],
        courses=[
            CourseOut(
                person_id=c.person_id,
                name=names.get(c.person_id, ""),
                family=c.family,
                level=c.level,
                start_turn=c.start_turn,
                end_turn=c.end_turn,
                until=format_turn(c.end_turn),
                cost_cents=c.cost_cents,
            )
            for c in t.courses
            if c.company_id == company_id
        ],
        course_levels=[
            CourseLevelOut(
                key=k, months=v.months, cost_cents=tr.course_cost(state, company_id, k, balance)
            )
            for k, v in balance.talent.training.courses.items()
        ],
        budgets=[
            BudgetOut(
                unit_id=b.unit_id,
                unit_name=units.get(b.unit_id, ""),
                cents_year=b.cents_year,
                spent_cents=b.spent_cents if b.year == ac.year_of(state.turn) else 0,
                owner=person_name(state.person(owner.person_id)) if owner is not None else None,
            )
            for b in t.budgets
            if b.company_id == company_id
        ],
        centres=[
            CentreOut(
                facility_id=f.id,
                region_label=data.game_data.region(f.region).label,
                places=f.capacity,
                status=f.status,
                ready_turn=f.ready_turn,
                ready=format_turn(f.ready_turn),
            )
            for f in state.facilities
            if f.company_id == company_id and f.kind == kind
        ],
        centre_sizes=list(balance.facility.kinds[kind].sizes or balance.facility.sizes),
        staff=_staff(state, company_id, data),
        units=[
            TrainingUnitOut(unit_id=u.id, name=u.name)
            for u in state.units
            if u.company_id == company_id and u.status == "active"
        ],
    )
