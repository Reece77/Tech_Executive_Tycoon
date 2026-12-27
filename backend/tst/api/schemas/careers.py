"""People depth responses (docs/formulas.md 68.10; M63). Only what 68.10 allows: stated wishes,
promises and their deadlines, a mentor pair with its effect as a band, morale reasons, the
contract's term and the talks open now, and chemistry as bands estimated from labels. Never
the true ambitions, a reservation, loyalty, a relationship's value or chemistry's value."""

from __future__ import annotations

from pydantic import BaseModel, Field


class PersonPromiseOut(BaseModel):
    id: int
    kind: str = Field(description="promotion | raise | project | team | time_off | mentor")
    words: str
    made_turn: int
    deadline_turn: int
    deadline: str
    status: str = Field(description="open | kept | broken")


class MentorOut(BaseModel):
    person_id: int = Field(description="The mentor (on a mentee's page) or the mentee")
    name: str
    start_turn: int
    since: str
    effect: str = Field(description="hurts | little | some | good | strong, from their label")


class ReasonOut(BaseModel):
    key: str
    words: str
    points: float = Field(description="Morale points, signed, to one decimal")


class CareerOut(BaseModel):
    person_id: int
    stated: list[str] = Field(description="The wishes they have stated, in words")
    stated_turn: int | None
    promises: list[PersonPromiseOut]
    mentor: MentorOut | None
    mentees: list[MentorOut]
    reasons_now: list[ReasonOut] = Field(description="This month's top three morale reasons")
    reasons_year: list[ReasonOut] = Field(description="The last twelve months' top three")
    contract_until: int | None = Field(description="The turn their contract's term ends")
    contract_ends: str | None
    renewal_due: bool
    raise_asked_turn: int | None
    approach_id: int | None = Field(description="A rival's approach they told you of")
    occasions: list[str] = Field(
        description="Contract talks open now: renewal | raise | counter (68.6)"
    )
    # M66 (review 11 #33): what a contract package may hold (balance careers.contract)
    equity_options_bp: list[int] = Field(description="Options a package may offer, bp")
    term_options: list[int] = Field(description="Terms a package may choose, months")
    default_term: int = Field(description="The term offered unless chosen, months")


class ChemistryPairOut(BaseModel):
    a_id: int
    a_name: str
    b_id: int
    b_name: str
    label: str = Field(description="Their relationship's label as you see it")
    effect_pct: float = Field(description="The pair's part of the unit's output effect, percent")


class UnitChemistryOut(BaseModel):
    unit_id: int | None = Field(description="None: people reporting to the company's root")
    name: str
    members: int
    band: str = Field(description="poor | weak | neutral | good | strong, from labels")
    band_next_year: str = Field(description="The same in a year if nobody joins or leaves")
    effect_pct: float = Field(description="Estimated output change, percent to a tenth")
    effect_pct_next_year: float
    helps: list[ChemistryPairOut] = Field(description="Up to three pairs that help it most")
    hurts: list[ChemistryPairOut] = Field(description="Up to three pairs that hurt it most")


class ChemistryChangeOut(BaseModel):
    unit_id: int | None
    name: str
    effect_pct: float = Field(description="Its output effect in a year without the move")
    effect_pct_after: float = Field(description="The same with the move")


class ChemistryMoveOut(BaseModel):
    """71.5: a hire or a move, estimated from labels; strangers count as neutral."""

    person_id: int
    name: str
    on_staff: bool
    joins: ChemistryChangeOut
    leaves: ChemistryChangeOut | None = Field(description="The unit they leave, on a move")


class AssignMentorIn(BaseModel):
    mentor_id: int
