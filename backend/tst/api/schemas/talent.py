"""The Talent screens' schemas (docs/formulas.md 69.9, M70): Scouting, Shortlist, Universities
and Training. Every range is a displayed range (the company's own, or a scout's report as the
scout wrote it); no true attribute, potential, bias, shortlist or acceptance term appears."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from tst.api.schemas.people import AttributeOut, RangeOut


class TalentScoutOut(BaseModel):
    person_id: int
    name: str
    region: str | None = Field(default=None, description="regions.yaml key; None: unassigned")
    region_label: str | None = None
    family: str | None = Field(default=None, description="The family they look for; None: any")
    specialism: str | None = Field(default=None, description="The family they read best")
    watching: int = 0
    watch_limit: int = Field(description="How many people they can watch at once")
    travel_cents: int = 0


class ScoutReportOut(BaseModel):
    scout_id: int
    scout_name: str
    months: int = Field(description="Months watched")
    confidence: int = Field(description="The scout's confidence, whole percent")
    recommendation: str
    potential: RangeOut
    skills: list[AttributeOut]


class ProspectOut(BaseModel):
    person_id: int
    name: str
    age: int
    role: str | None
    role_label: str | None
    level: str | None
    region: str
    region_label: str
    source: Literal["rival", "freelancer", "graduate", "student"]
    university: str | None = None
    university_name: str | None = None
    employer: str | None = Field(default=None, description="A rival's employee: the rival")
    found_turn: int
    found: str = Field(description="The month they were found")
    shortlisted: bool
    approached: bool
    candidate: bool = Field(description="An open candidate of the company now")
    watcher_id: int | None = None
    potential: RangeOut = Field(description="The company's own range (§4)")
    skills: list[AttributeOut]
    reports: list[ScoutReportOut]


class UniversityOut(BaseModel):
    key: str
    name: str
    country: str
    region: str
    region_label: str
    prestige: int
    strengths: dict[str, int]
    class_size: int
    research: bool = Field(description="The company holds a research grant here")
    careers: bool = Field(description="The company holds a careers partnership here")
    research_fee_cents: int
    careers_fee_cents: int
    goodwill: str = Field(description="Goodwill as a word")


class ReputationOut(BaseModel):
    region: str
    region_label: str
    word: str


class InternOut(BaseModel):
    person_id: int
    name: str
    university_name: str | None
    start_turn: int
    end_turn: int
    working: bool
    until: str = Field(description="Their last month")


class PlaceOut(BaseModel):
    person_id: int
    name: str
    university_name: str | None
    offered_turn: int
    join_turn: int
    joins: str = Field(description="The September they join")
    status: Literal["pending", "accepted", "declined"]
    intern: bool


class GraduateOut(BaseModel):
    person_id: int
    name: str
    university_name: str | None
    joined_turn: int
    joined: str


class CourseOut(BaseModel):
    person_id: int
    name: str
    family: str
    level: str
    start_turn: int
    end_turn: int
    cost_cents: int
    until: str = Field(description="The course's last month")


class CourseLevelOut(BaseModel):
    key: str
    months: int
    cost_cents: int = Field(description="This month's price, the centre's saving included")


class BudgetOut(BaseModel):
    unit_id: int
    unit_name: str
    cents_year: int
    spent_cents: int
    owner: str | None = Field(description="The hiring area's owner, who spends it; None: you")


class CentreOut(BaseModel):
    facility_id: int
    region_label: str
    places: int = Field(description="Course places it serves")
    status: Literal["building", "live", "closed"]
    ready_turn: int
    ready: str


class StaffOut(BaseModel):
    """One of the company's people, for the scout and course pickers."""

    person_id: int
    name: str
    role_label: str | None
    scout: bool = Field(description="In the talent scout role")
    on_course: bool


class TrainingUnitOut(BaseModel):
    unit_id: int
    name: str


class TalentScreenOut(BaseModel):
    turn: int
    month: str
    families: list[str]
    regions: list[ReputationOut] = Field(description="Every region with its reputation word")
    scouts: list[TalentScoutOut]
    prospects: list[ProspectOut]
    pool_cap: int
    universities: list[UniversityOut]
    interns: list[InternOut]
    intern_cap: int
    interns_this_summer: int
    places: list[PlaceOut]
    graduates: list[GraduateOut]
    courses: list[CourseOut]
    course_levels: list[CourseLevelOut]
    budgets: list[BudgetOut]
    centres: list[CentreOut]
    centre_sizes: list[int]
    staff: list[StaffOut]
    units: list[TrainingUnitOut] = Field(description="Active units a training budget can go to")


TalentKind = Literal[
    "assign_scout",
    "end_scout",
    "shortlist",
    "dismiss_prospect",
    "watch",
    "stop_watching",
    "approach_prospect",
    "sign_partnership",
    "end_partnership",
    "take_intern",
    "offer_place",
    "book_course",
    "set_training_budget",
    "build_training_centre",
]


class TalentActionIn(BaseModel):
    kind: TalentKind
    scout_id: int | None = None
    person_id: int | None = None
    region: str | None = None
    family: str | None = None
    on: bool = True
    university: str | None = None
    partnership: Literal["research", "careers"] | None = None
    level: str | None = None
    unit_id: int | None = None
    cents_year: int | None = None
    places: int | None = None  # a training centre's size
