"""Schemas for M78's tunables (ADR-0008, docs/formulas.md 72): `scaleview.*` in balance.yaml. Model
definitions only, so `tst.sim.data_models` can import them without a cycle."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class PreviewBalance(_Frozen):
    """72.2: how far a preview looks and how it judges what it finds."""

    horizon_months: int = Field(ge=12)  # months a market preview is projected over
    comfort: float = Field(gt=0, le=1)  # "you can afford this": the need is at most this x cash
    new_line_brand: float = Field(ge=0, le=100)  # brand of a line the company does not have yet
    new_line_marketing_cents: int = Field(ge=0)  # and its marketing a month, a running cost
    ramp_months: int = Field(ge=1)  # months a plant takes to fill once live


class MvnoBalance(_Frozen):
    """72.3: renting a network owner's capacity."""

    setup_cents: int = Field(ge=0)  # integration with the host's core, SIMs and billing
    monthly_cents: int = Field(ge=0)  # the host's minimum platform fee a month
    coverage: float = Field(gt=0, le=1)  # of the region's people, on the host's network
    appeal: float = Field(gt=0, le=1)  # traffic behind the host's own customers
    energy: int = Field(ge=0)  # founder energy to sign or end an agreement


class CityBalance(_Frozen):
    """72.4: a city's spectrum, leased from its licence holder."""

    mhz: float = Field(gt=0)  # leased on the band chosen
    price_mult: float = Field(ge=1)  # x a seeded auction's reserve a MHz a person
    term_years: int = Field(ge=1)


class DividendBalance(_Frozen):
    """72.5: a dividend inside a bank's capital buffer, by how much of the buffer is left: the
    share of the last year's profit its regulator lets it pay (Basel III's conservation steps)."""

    steps: tuple[float, float, float, float]  # payout by quarter of the buffer left
    keep_months: float = Field(ge=0)  # months of its own costs a subsidiary keeps

    @model_validator(mode="after")
    def _rising(self) -> DividendBalance:
        if list(self.steps) != sorted(self.steps) or not 0 <= self.steps[0] <= self.steps[-1] <= 1:
            raise ValueError("scaleview.runway.dividend.steps rise from 0 to at most 1")
        return self


class UnitLoanBalance(_Frozen):
    """72.5: a loan secured on the units a company owns (instrument `unit_loan`)."""

    advance: float = Field(gt=0, lt=1)  # most lent, of the units' value
    covenant: float = Field(gt=0, lt=1)  # breached when the loan passes this share of the value
    spread_bp: int = Field(ge=0)  # over the base rate a year
    term_months: int = Field(ge=1)
    interest_only_months: int = Field(ge=0)


class SaleBalance(_Frozen):
    """72.5: what a buyer pays for a bank."""

    earnings_multiple: float = Field(gt=0)  # x the last year's profit
    book_floor: float = Field(ge=0, le=1)  # and at least this x its equity
    book_cap: float = Field(ge=1)  # and at most this x its equity
    max_minority: float = Field(gt=0, lt=1)  # most of a bank sold while keeping control
    minority_discount: float = Field(ge=0, lt=1)  # a minority stake's price below its share


class RunwayBalance(_Frozen):
    """72.5: warnings to a parent whose cash runs out beside a profitable unit."""

    months: tuple[int, ...] = Field(min_length=1)  # runway thresholds, longest first
    profit_months: int = Field(ge=1)  # a unit is profitable on its last this many months together
    energy: int = Field(ge=0)  # founder energy a dividend, stake, loan or sale takes
    dividend: DividendBalance
    loan: UnitLoanBalance
    sale: SaleBalance

    @model_validator(mode="after")
    def _falling(self) -> RunwayBalance:
        if list(self.months) != sorted(set(self.months), reverse=True) or self.months[-1] < 1:
            raise ValueError("scaleview.runway.months fall, each at least 1")
        return self


class ScaleviewBalance(_Frozen):
    """balance.yaml scaleview.* (formulas.md 72)."""

    roaming: float = Field(ge=0, le=1)
    preview: PreviewBalance
    mvno: MvnoBalance
    city: CityBalance
    runway: RunwayBalance
