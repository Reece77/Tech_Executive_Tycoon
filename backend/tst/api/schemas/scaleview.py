"""The scale preview's request and response (M78, docs/formulas.md 72.2)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from tst.api.schemas.people import EnergyOut


class ScalePreviewIn(BaseModel):
    """A capital-heavy order as its screen has it; each kind reads its own fields."""

    kind: Literal[
        "spectrum",
        "towers",
        "radios",
        "city",
        "mvno",
        "fibre",
        "cable",
        "partner_bank",
        "charter",
        "fab",
        "refinery",
        "power_plant",
        "cell_plant",
        "vehicle_plant",
        "assembly",
        "data_centre",
        "depot",
        "drug_plant",
        "programme",
        "launch_vehicle",
        "constellation",
    ]
    region: str | None = None
    regions: list[str] = Field(default=[], max_length=20)
    city: str | None = None
    country: str | None = None
    size: float = Field(default=0, ge=0, le=1e9, description="In the order's own unit")
    auction_id: int | None = None
    blocks: int = 0
    limit_cents: int = Field(default=0, ge=0)
    host_id: int | None = None
    band: str | None = None
    generation: str | None = None
    vendor: str | None = None
    km: float = Field(default=0, ge=0, le=1e6)
    what: str | None = Field(
        default=None,
        description="A node, recipe, plant type, chemistry, product category, plant kind or "
        "indication",
    )
    duv: bool = False
    own_tools: bool = False
    prepay: bool = False
    on_site: bool = Field(default=False, description="A power plant behind a site's meter")
    modality: str = "small_molecule"
    ai: bool = False
    programme_id: int | None = None
    product_id: int | None = None
    payload_kg: float = Field(default=0, ge=0, le=1e7)
    reuse: str = "expendable"
    constellation_kind: str = "broadband"
    shells: int = Field(default=1, ge=0, le=100)
    mass_kg: float = Field(default=0, ge=0, le=1e6)
    life_months: int = Field(default=0, ge=0, le=1200)
    build_per_month: int = Field(default=0, ge=0, le=100_000)
    launches_per_month: int = Field(default=0, ge=0, le=1000)
    vehicle_product_id: int | None = None
    d2d: bool = False
    insured: bool = True


class SmallerWayOut(BaseModel):
    key: str
    label: str
    text: str


class ScalePreviewOut(BaseModel):
    """What an order would take, from public numbers at this month's prices: the scale that breaks
    even, the months until it does, and the cash with its operating losses."""

    title: str
    verdict: Literal["affordable", "borrow", "raise", "beyond", "loses", "never"]
    text: str = Field(description="The verdict in plain words")
    scale_text: str = Field(description="The scale that breaks even")
    limit_text: str | None = Field(description="The most there is of it; none: nothing limits it")
    expected_text: str | None = Field(description="What it would win at today's prices")
    months: int | None = Field(description="Months until it pays its own way")
    capex_cents: int
    losses_cents: int = Field(description="Operating losses before it does")
    need_cents: int = Field(description="Cash in all")
    cash_cents: int
    credit_cents: int = Field(description="What lenders would add now")
    assumptions: list[str]
    smaller: list[SmallerWayOut]


class OwnedUnitOut(BaseModel):
    """A bank, insurer or subsidiary the company owns, and what it can do for its owner now
    (72.5)."""

    kind: Literal["bank", "insurer", "subsidiary"]
    id: int
    name: str
    profitable: bool
    month_profit_cents: int = Field(description="Average of its last months")
    public_value_cents: int = Field(
        description="What the whole of it is worth from public numbers: a bank's books and profit, "
        "a subsidiary's displayed value range (28.1)"
    )
    share: float = Field(description="The part you hold, 0-1")
    dividend_cents: int = Field(description="The most that comes to you now")
    dividend_paid_cents: int = Field(description="What it pays all its owners for that")
    dividend_approval: str | None = Field(description="The regulator's approval it takes, if any")
    dividend_problem: str | None
    stake_max: float = Field(description="The most more of it you can sell and keep control, 0-1")
    stake_price_cents: int = Field(description="What that would bring")
    stake_problem: str | None
    sale_cents: int = Field(description="What selling all you hold brings, before a unit loan")
    sale_problem: str | None


class RunwayOut(BaseModel):
    """The company's runway beside the businesses it owns, and its options."""

    cash_cents: int
    months: float | None = Field(description="Months of cash at today's burn; none: not burning")
    warned_months: list[int] = Field(description="Warnings standing, by their months")
    units: list[OwnedUnitOut]
    loan_max_cents: int = Field(description="What a loan against them would add now")
    loan_problem: str | None
    energy: int = Field(description="Founder energy each option takes")


class UnitDividendIn(BaseModel):
    kind: Literal["bank", "insurer", "subsidiary"]
    id: int
    amount_cents: int = Field(gt=0, description="What the unit pays all its owners")


class BankStakeIn(BaseModel):
    bank_id: int
    stake: float = Field(gt=0, lt=1)


class SellUnitIn(BaseModel):
    kind: Literal["bank", "insurer", "subsidiary"]
    id: int


class RunwayActionOut(BaseModel):
    runway: RunwayOut
    energy: EnergyOut
    unread_inbox: int
