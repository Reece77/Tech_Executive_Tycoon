"""The talent pipeline's records (docs/formulas.md 69, M70): GameState's `talent` sub-state.

- `Assignment`: a scout's region, family and specialism (69.1).
- `PoolEntry`: a person in a company's talent pool or on its shortlist (69.2).
- `Report`: one scout's report on one person (69.3); its bias is HIDDEN.
- `Partnership`, `Goodwill`: a company's partnerships and goodwill at a university (69.5).
- `Intern`, `Place`, `Graduate`: internships, graduate places and own graduates (69.5).
- `Reputation`: employer reputation by region (69.4).
- `Course`, `TrainingBudget`: training (69.7).
- `RivalShortlist`: a rival's pick from the player's pool (69.6); HIDDEN whole.

The API reads these only through `tst.api.talent_views`, which lists exactly what it shows."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from tst.sim.hidden import HIDDEN
from tst.sim.people.models import RevealRecord
from tst.sim.talent.config import PartnershipKind, Source

type PlaceStatus = Literal["pending", "accepted", "declined"]


@dataclass(frozen=True, slots=True)
class Assignment:
    scout_id: int  # the scout's person id
    company_id: int
    region: str  # regions.yaml key
    family: str | None  # a skill family, or None for every family
    specialism: str  # the family the scout reads best (69.1)
    since_turn: int


@dataclass(frozen=True, slots=True)
class PoolEntry:
    company_id: int
    person_id: int
    found_turn: int
    source: Source
    scout_id: int | None = None  # the finding scout; None for a university's first look
    university: str | None = None  # universities.yaml key of a graduate or student
    shortlisted: bool = False
    approached_turn: int | None = None
    watcher_id: int | None = None  # the scout watching them


@dataclass(frozen=True, slots=True)
class Report:
    """A scout's report (69.3): half-widths and centre offsets as §4's, plus the bias."""

    scout_id: int
    person_id: int
    company_id: int
    created_turn: int
    months: int  # months watched
    attributes: tuple[tuple[str, RevealRecord], ...]  # skills (skills.yaml order), then PA
    bias_pa: float = field(metadata=HIDDEN)  # HIDDEN: potential points
    bias_skill: float = field(metadata=HIDDEN)  # HIDDEN: skill points

    def record(self, key: str) -> RevealRecord:
        for k, rec in self.attributes:
            if k == key:
                return rec
        raise KeyError(key)


@dataclass(frozen=True, slots=True)
class Partnership:
    company_id: int
    university: str
    kind: PartnershipKind
    since_turn: int
    due_turn: int  # the next yearly fee


@dataclass(frozen=True, slots=True)
class Goodwill:
    company_id: int
    university: str
    value: float  # 0-100


@dataclass(frozen=True, slots=True)
class Intern:
    company_id: int
    person_id: int
    university: str | None
    start_turn: int
    end_turn: int  # their last month


@dataclass(frozen=True, slots=True)
class Place:
    """A graduate place offered (69.5): answered in phase 8 of the month it was offered."""

    company_id: int
    person_id: int
    university: str | None
    offered_turn: int
    join_turn: int  # the September they join
    status: PlaceStatus = "pending"
    intern: bool = False  # offered at the end of an internship


@dataclass(frozen=True, slots=True)
class Graduate:
    """An own graduate (69.5): kept while they are on staff."""

    company_id: int
    person_id: int
    university: str | None
    joined_turn: int
    ca_mark: float = field(metadata=HIDDEN)  # HIDDEN: true CA at the year's mark (69.4)
    mark_turn: int
    growing: bool = field(default=False, metadata=HIDDEN)  # HIDDEN: CA rose over the last year


@dataclass(frozen=True, slots=True)
class Reputation:
    company_id: int
    region: str
    value: float  # 0-100


@dataclass(frozen=True, slots=True)
class Course:
    company_id: int
    person_id: int
    family: str
    level: str
    start_turn: int
    end_turn: int  # the last month of the course
    gain: float  # skill points at full room (the centre's gain included)
    cost_cents: int


@dataclass(frozen=True, slots=True)
class TrainingBudget:
    company_id: int
    unit_id: int
    cents_year: int
    year: int  # the calendar year `spent_cents` belongs to
    spent_cents: int = 0


@dataclass(frozen=True, slots=True)
class RivalShortlist:
    """A rival's pick from the player's pool (69.6). HIDDEN whole: its existence is the hidden
    value."""

    rival_id: int = field(metadata=HIDDEN)
    person_id: int = field(metadata=HIDDEN)
    turn: int = field(metadata=HIDDEN)


@dataclass(frozen=True, slots=True)
class TalentState:
    """GameState.talent (M70): every collection sorted by its key."""

    assignments: tuple[Assignment, ...] = ()  # by scout id
    pool: tuple[PoolEntry, ...] = ()  # by (company id, person id)
    reports: tuple[Report, ...] = ()  # by (scout id, person id)
    partnerships: tuple[Partnership, ...] = ()  # by (company id, university, kind)
    goodwill: tuple[Goodwill, ...] = ()  # by (company id, university)
    interns: tuple[Intern, ...] = ()  # by person id
    places: tuple[Place, ...] = ()  # by person id
    graduates: tuple[Graduate, ...] = ()  # by person id
    reputation: tuple[Reputation, ...] = ()  # by (company id, region)
    courses: tuple[Course, ...] = ()  # by person id
    budgets: tuple[TrainingBudget, ...] = ()  # by (company id, unit id)
    shortlists: tuple[RivalShortlist, ...] = ()  # by (rival id, person id)

    @property
    def empty(self) -> bool:
        return self == EMPTY

    def entry(self, company_id: int, person_id: int) -> PoolEntry | None:
        for e in self.pool:
            if e.company_id == company_id and e.person_id == person_id:
                return e
        return None

    def assignment(self, scout_id: int) -> Assignment | None:
        for a in self.assignments:
            if a.scout_id == scout_id:
                return a
        return None

    def report(self, scout_id: int, person_id: int) -> Report | None:
        for r in self.reports:
            if r.scout_id == scout_id and r.person_id == person_id:
                return r
        return None

    def course(self, person_id: int) -> Course | None:
        for c in self.courses:
            if c.person_id == person_id:
                return c
        return None

    def reputation_of(self, company_id: int, region: str) -> Reputation | None:
        for r in self.reputation:
            if r.company_id == company_id and r.region == region:
                return r
        return None

    def goodwill_of(self, company_id: int, university: str) -> float:
        for g in self.goodwill:
            if g.company_id == company_id and g.university == university:
                return g.value
        return 0.0

    def people(self) -> set[int]:
        """Person ids the pipeline needs loaded: pool entries, interns, places, graduates."""
        ids = {e.person_id for e in self.pool}
        ids.update(i.person_id for i in self.interns)
        ids.update(p.person_id for p in self.places if p.status != "declined")
        ids.update(g.person_id for g in self.graduates)
        return ids


EMPTY = TalentState()
