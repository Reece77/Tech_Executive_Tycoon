"""The scale preview's request and response (M78, docs/formulas.md 72.2)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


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
