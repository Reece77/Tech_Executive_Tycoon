"""Automation records (docs/formulas.md 40, M27a)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

# What one line of an owner's month was (40.3, 40.4).
type DecisionKind = Literal[
    "decision",  # the right rule acted
    "mistake",  # the area's stated mistake acted (visible as a misstep)
    "proposal",  # at or above the limit, or a one-off: waiting for the player
    "no_time",  # the owner's energy ran out before this area (40.3)
    "over_budget",  # the owner's month had committed monthly_limit_mult x its limit (40.2)
    "event",  # a routine event answered for the player (40.5)
    "kpi",  # an area KPI's value at the month's start: text = the KPI key (40.4)
]
type OwnerKind = Literal["seat", "ceo", "lead", "subsidiary_ceo"]


@dataclass(frozen=True, slots=True)
class AreaOwner:
    """A person who runs an area of a company (40.1). No row: the player manages it."""

    company_id: int
    area: str  # balance.automation.areas key
    person_id: int
    limit_cents: int  # per decision; at or above it a decision becomes a proposal (40.2)
    priority: int  # the order the owner runs its areas in, lowest first (40.3)
    since_turn: int
    answer_events: bool = True  # "Let them answer routine events" (40.5)
    allow_bold: bool = False  # press: "allow bold claims" (40.6)
    budget_cents: int = (
        0  # M27b: a yearly budget the player sets (exploration, lobbying, screening)
    )
    guardrails: tuple[tuple[str, float], ...] = ()  # M27b: the player's guardrails, by key

    def guardrail(self, key: str, default: float) -> float:
        """A guardrail the player set for the area, else the area's default (40.7)."""
        return next((v for k, v in self.guardrails if k == key), default)


@dataclass(frozen=True, slots=True)
class AreaDecision:
    """One logged line of an owner's month (40.3's visible record; 40.4's digest)."""

    company_id: int
    turn: int
    seq: int  # order within the company's month
    area: str
    person_id: int
    kind: DecisionKind
    text: str
    commitment_cents: int = 0  # cash cost over 12 months plus fixed obligations (40.2)
    ref_id: int | None = None  # the proposal or event it concerns


@dataclass(frozen=True, slots=True)
class HeadcountTarget:
    """A unit's headcount in one role that the Hiring owner fills (M27b sub-task 9)."""

    company_id: int
    unit_id: int
    role: str
    target: int
    set_turn: int


# --- M76: succession (formulas.md 70) ----------------------------------------------------------

# A deputy's standing: the player named them; the area's delegate proposed them (not in force
# until the player agrees); or the player turned the proposal down (kept so the delegate does
# not ask again at once).
type DeputyStatus = Literal["named", "proposed", "declined"]
# Why an owned area does nothing: no yearly budget, or its owner never has time for it.
type StallReason = Literal["budget", "time"]


@dataclass(frozen=True, slots=True)
class Deputy:
    """Who takes an area over the day its owner leaves (70.1)."""

    company_id: int
    area: str
    person_id: int
    status: DeputyStatus
    since_turn: int


@dataclass(frozen=True, slots=True)
class Vacancy:
    """An area whose owner left with no deputy (70.2), with the owner's terms, which the next
    owner inherits. It lasts until the area is given to someone or switched off on purpose."""

    company_id: int
    area: str
    person_id: int  # who ran it
    name: str  # their name: they may have left the save's live people
    since_turn: int
    limit_cents: int
    answer_events: bool = True
    allow_bold: bool = False
    budget_cents: int = 0
    guardrails: tuple[tuple[str, float], ...] = ()


@dataclass(frozen=True, slots=True)
class Stall:
    """An owned area that does nothing (70.2): what it lacks, and since when."""

    company_id: int
    area: str
    reason: StallReason
    since_turn: int


@dataclass(frozen=True, slots=True)
class StaffMonth:
    """The player's company at one month end (70.3): people on staff, and the key people who
    gave notice that month."""

    turn: int
    headcount: int
    key_exits: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class Notice:
    """Something said once (70.3, 70.4): `kind` and what it is about."""

    kind: Literal["launch_ready", "headcount_fall", "key_exits"]
    turn: int
    ref_id: int = 0  # launch_ready: the product; headcount_fall: staff then; key_exits: how many
    was: int = 0  # headcount_fall: the staff it fell from


@dataclass(frozen=True, slots=True)
class SuccessionState:
    """GameState's `succession` sub-state (M76, formulas.md 70)."""

    deputies: tuple[Deputy, ...] = ()
    vacancies: tuple[Vacancy, ...] = ()
    stalls: tuple[Stall, ...] = ()
    staff: tuple[StaffMonth, ...] = ()  # the last succession.keep_months
    notices: tuple[Notice, ...] = ()

    def deputy(self, company_id: int, area: str) -> Deputy | None:
        return next(
            (d for d in self.deputies if (d.company_id, d.area) == (company_id, area)), None
        )

    def vacancy(self, company_id: int, area: str) -> Vacancy | None:
        return next(
            (v for v in self.vacancies if (v.company_id, v.area) == (company_id, area)), None
        )
