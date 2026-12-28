"""Automation everywhere (M27a, formulas.md 40.8, 40.11): areas, owners, eligibility, fit
bands, limits, priorities, energy, decisions, proposals, digests and records. Never a true
skill or score, the quality probability, a draw, or which option was best."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from tst.api.schemas.people import EnergyOut


class CandidateOut(BaseModel):
    person_id: int
    name: str
    role: str
    kind: Literal["seat", "ceo", "lead", "subsidiary_ceo"]
    fit: str = Field(description="weak fit, fair fit or strong fit, from displayed ranges")
    energy_left: int = Field(description="Automation energy a month left after their areas")


class GuardrailOut(BaseModel):
    """M27b (40.7): one of the area's guardrails, the player's value or the default."""

    key: str
    value: float
    default: float


class CompanyChoiceOut(BaseModel):
    """M27b: a company of the group the Automation screen can switch to."""

    company_id: int
    name: str
    subsidiary: bool


class HeadcountTargetOut(BaseModel):
    """M27b sub-task 9: a unit's headcount target in one role, which Hiring fills."""

    unit_id: int
    unit_name: str
    role: str
    role_label: str
    target: int
    staff: int
    gap: int = Field(description="Hires still short after open plans")


class UnitChoiceOut(BaseModel):
    unit_id: int
    name: str


class RoleChoiceOut(BaseModel):
    key: str
    label: str


class DeputyOut(BaseModel):
    """M76 (70.1): who takes the area over when its owner leaves, once the player agrees."""

    person_id: int
    name: str
    role: str
    fit: str
    status: Literal["named", "proposed"] = Field(
        description="proposed: the owner's suggestion, not in force until you agree"
    )


class AreaOut(BaseModel):
    area: str
    label: str
    seat: str | None
    status: Literal["manage", "automated", "cant"]
    reason: str | None = Field(None, description="Can't automate yet: why, and how to fix it")
    owner: CandidateOut | None = None
    candidates: list[CandidateOut]
    limit_cents: int | None = None
    priority: int | None = None
    answer_events: bool = True
    allow_bold: bool = False
    events: bool = Field(description="The area answers routine events of its categories")
    energy: int = Field(description="Energy an owner spends a month running it")
    decisions: int = Field(description="Decisions this month")
    mistakes: int = Field(description="Visible missteps this month")
    proposals_waiting: int
    no_time: bool
    over_budget: bool
    screen: str = Field(description="The front-end path of the area's own screen")
    budget_cents: int = Field(0, description="M27b: the area's yearly budget (0: off)")
    budgeted: bool = Field(False, description="M27b: the area spends only within a budget")
    guardrails: list[GuardrailOut] = Field(default_factory=list)
    deputy: DeputyOut | None = None
    vacant: str | None = Field(None, description="M76: nobody runs it: who left, and when")
    stalled: str | None = Field(None, description="M76: it has an owner but does nothing: why")
    owner_morale: float | None = Field(None, description="M76: as on the People screen")
    owner_morale_change: int | None = Field(
        None, description="M76: points over the last three months"
    )
    at_risk: bool = Field(False, description="M76: the owner may leave (morale, a rival's offer)")


class AutomationOut(BaseModel):
    company_id: int
    company_name: str
    areas: list[AreaOut]
    default_limit_cents: int
    stop_for_approvals: bool
    companies: list[CompanyChoiceOut] = Field(default_factory=list)
    subsidiary: bool = False
    headcount_targets: list[HeadcountTargetOut] = Field(default_factory=list)
    units: list[UnitChoiceOut] = Field(default_factory=list)
    roles: list[RoleChoiceOut] = Field(default_factory=list, description="Roles a target may name")
    deputies_proposed: int = Field(0, description="M76: proposals waiting, in the whole group")


class AssignmentOut(BaseModel):
    area: str
    label: str
    person_id: int
    name: str
    fit: str
    limit_cents: int


class AutomatePlanOut(BaseModel):
    assignments: list[AssignmentOut]
    left_out: list[str] = Field(description="Areas nobody can run yet")


class AreaOwnerIn(BaseModel):
    area: str
    person_id: int
    limit_cents: int | None = Field(None, ge=0)
    priority: int | None = Field(None, ge=0)
    company_id: int | None = Field(None, description="M27b: a subsidiary; null: your company")


class DeputyIn(BaseModel):
    area: str
    person_id: int | None = Field(description="null: clear the deputy, or decline the proposal")
    company_id: int | None = None


class AreaIn(BaseModel):
    area: str
    company_id: int | None = None


class GuardrailIn(BaseModel):
    key: str
    value: float = Field(ge=0)


class AreaSettingsIn(BaseModel):
    area: str
    limit_cents: int | None = Field(None, ge=0)
    priority: int | None = Field(None, ge=0)
    answer_events: bool | None = None
    allow_bold: bool | None = None
    company_id: int | None = None
    budget_cents: int | None = Field(None, ge=0)
    guardrails: list[GuardrailIn] | None = None


class AutomateAllIn(BaseModel):
    """The plan the player confirmed (from GET automation/plan)."""

    assignments: list[AreaOwnerIn]


class HeadcountTargetIn(BaseModel):
    unit_id: int
    role: str
    target: int = Field(ge=0)
    company_id: int | None = None


class AutomationActionOut(BaseModel):
    automation: AutomationOut
    energy: EnergyOut
    unread_inbox: int


class KpiOut(BaseModel):
    key: str
    label: str
    now: int
    last: int | None
    target: int | None
    money: bool
    text: str


class DigestAreaOut(BaseModel):
    area: str
    label: str
    person_id: int
    owner: str
    did: int
    lines: list[str]
    committed_cents: int
    limit_cents: int
    mistakes: list[str]
    proposals: list[int]
    kpis: list[KpiOut]
    notes: list[str]


class DigestOut(BaseModel):
    turn: int
    month: str
    opening: str
    areas: list[DigestAreaOut]
    attention: list[str]
    quarter_reports: bool
    unowned: list[str] = Field(
        default_factory=list, description="M76: a line for each area that ran with no owner"
    )
    leaving: list[str] = Field(default_factory=list, description="M76: who gave notice")
    inbox_item_id: int | None = None
    items: list[int] = Field(
        default_factory=list, description="Inbox items the automated areas produced this month"
    )


class RecordOut(BaseModel):
    """An owner's record (40.3): outcomes only."""

    person_id: int
    name: str
    areas: list[str]
    decisions_year: int
    mistakes_year: int
    proposals: int
    proposals_approved: int
    proposals_declined: int
    proposals_expired: int
    pitches_hit: int
    pitches_missed: int
    recent: list[str]
    company_id: int = 0
    kpis: list[str] = Field(
        default_factory=list, description="M27b: their areas' KPIs at the latest month"
    )
