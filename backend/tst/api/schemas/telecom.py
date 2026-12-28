"""The Telecom screen (M53, docs/formulas.md 62): subscribers, coverage by region and generation,
capacity and quality, spectrum holdings, equipment by vendor, auctions and bans. Public figures
only (62.5): never a rival's auction value, a seeded auction's or ban's month before it is
announced, or 6G's month before it comes."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from tst.api.schemas.people import EnergyOut


class NetworkGenerationOut(BaseModel):
    key: str
    label: str
    open: bool = Field(description="Commercial somewhere in the world now")
    first: str | None = Field(default=None, description="Its first commercial month, once open")
    feature_points: float


class RegionNetworkOut(BaseModel):
    region: str
    label: str
    mobile_market: float = Field(description="Mobile subscriptions in the region (game scale)")
    fixed_market: float
    mobile_subscribers: float = Field(description="Yours, every mobile line")
    fixed_subscribers: float
    wholesale_contracts: float
    sites: int
    coverage: float = Field(description="Population your network covers (0-1)")
    hosted_coverage: float = Field(
        description="M78 (72.3): more people your lines reach on an MVNO host's network (0-1)"
    )
    coverage_by_generation: dict[str, float]
    best_generation: str | None
    capacity_gb: float = Field(description="Your network's GB a month")
    demand_gb: float = Field(description="Your mobile subscribers' traffic, GB a month")
    quality: float = Field(description="Capacity over demand, at most 1")
    homes_passed: float
    households: float
    licensed: dict[str, float] = Field(description="Band -> licensed share of the region")
    mhz: dict[str, float] = Field(description="Band -> population-weighted MHz you hold")
    mhz_held: dict[str, float] = Field(
        description="M71 (playtest 7 bug 26): band -> MHz your licences hold in the region's areas"
    )
    neutrality: bool = Field(description="A net-neutrality rule is in force in the region")
    rivals: list[OperatorShareOut]


class OperatorShareOut(BaseModel):
    name: str
    subscribers: float
    share: float


class RadioOut(BaseModel):
    facility_id: int
    region: str
    region_label: str
    generation: str
    vendor: str
    vendor_label: str
    overlay: bool
    sites: int
    live_sites: int
    status: str
    ready: str
    dark: int
    replaced: int
    owed: int = Field(description="Sites its bans make it replace by now")
    at_risk: int = Field(description="Sites announced bans will make it replace")
    replacing: int | None = Field(
        default=None, description="The record a rip-and-replace order replaces"
    )
    capex_cents: int
    capex_paid_cents: int


class FibreOut(BaseModel):
    facility_id: int
    region: str
    region_label: str
    homes_thousands: int
    status: str
    ready: str
    capex_cents: int


class CableOut(BaseModel):
    facility_id: int
    name: str
    regions: list[str]
    region_labels: list[str]
    km: float
    tbps: int
    status: str
    ready: str
    capex_cents: int


class SpectrumLicenceOut(BaseModel):
    id: int
    region: str
    area: str
    area_label: str
    band: str
    mhz: float
    paid_cents: int
    book_cents: int
    since: str
    expires: str
    obligation: float
    obligation_due: str | None
    status: str
    fines: int


class AwardOut(BaseModel):
    bidder: str
    blocks: int
    paid_cents: int
    yours: bool


class AuctionOut(BaseModel):
    id: int
    label: str
    region: str
    area: str
    area_label: str
    band: str
    mhz: float
    blocks: int
    reserve_cents: int = Field(description="A block")
    suggested_limit_cents: int = Field(description="M71 (review 12 A55): the bid box's first limit")
    month: str
    term_years: int
    obligation: float
    obligation_years: int
    status: Literal["announced", "closed"]
    biddable: bool
    my_blocks: int
    my_limit_cents: int
    rounds: int
    price_cents: int = Field(description="The final price a block (0 before it runs)")
    awards: list[AwardOut]


class VendorOut(BaseModel):
    key: str
    label: str
    price_mult: float
    world_share: float = Field(description="Its share of the RAN market this year (data)")
    radio_cents: dict[str, float] = Field(description="Generation -> a site's radios from it now")
    refused_in: list[str] = Field(description="Regions whose bans refuse new radios from it")
    refused_in_labels: list[str]  # M71 (review 12 A51): region labels


class BanOut(BaseModel):
    label: str
    vendor: str
    region: str
    area: str
    area_label: str  # M71 (review 12 A51)
    announced: str
    no_new: str
    replace_by: str | None
    scope: float


class LineOut(BaseModel):
    product_id: int
    name: str
    category: str
    zero_rating: bool
    satellite_partner: bool


class NetworkPaybackOut(BaseModel):
    region: str
    label: str
    cash_cents: int = Field(description="Cumulative cash flow since its first build")
    capex_cents: int = Field(description="Capex paid on its sites, radios, fibre and cables")
    last_year_cash_cents: int
    months_to_payback: float | None
    paid_back: str | None


class OperatorOut(BaseModel):
    name: str
    region: str
    mobile: float = Field(description="Real subscribers, millions, this year (data)")
    fixed: float
    supplier: str | None


class MvnoHostOut(BaseModel):
    company_id: int
    name: str
    subscribers: float


class MvnoOut(BaseModel):
    """M78 (72.3): selling mobile on a network owner's capacity in a region."""

    region: str
    label: str
    host: str | None = Field(description="Your host there, if you have an agreement")
    since: str | None
    hosts: list[MvnoHostOut] = Field(description="Operators that sell access, largest first")
    wholesale_share: float = Field(description="Share of the usual price a host charges")
    wholesale_cents: int = Field(description="A consumer line a month, wholly on the host")
    coverage: float = Field(description="People the host's network carries your lines to")
    setup_cents: int
    monthly_cents: int
    has_line: bool = Field(description="You have a mobile line to sell")


class CitySpectrumOut(BaseModel):
    band: str
    price_cents: int
    sites: int = Field(description="Sites that cover the whole city on this band")
    problem: str | None = Field(description="Why it can't be leased, in words")


class CityNetworkOut(BaseModel):
    """M78 (72.4): a network in one city."""

    city: str
    label: str
    region: str
    region_label: str
    people: float = Field(description="Mobile subscriptions in the city (game scale)")
    mhz: float
    years: int
    bands: list[CitySpectrumOut]


class TelecomScreenOut(BaseModel):
    month: str
    history: bool = Field(description="Rivals follow telecom.yaml before January 2026")
    generations: list[NetworkGenerationOut]
    regions: list[RegionNetworkOut]
    radios: list[RadioOut]
    fibres: list[FibreOut]
    cables: list[CableOut]
    licences: list[SpectrumLicenceOut]
    auctions: list[AuctionOut]
    vendors: list[VendorOut]
    bans: list[BanOut]
    lines: list[LineOut]
    payback: list[NetworkPaybackOut]
    operators: list[OperatorOut]
    mvnos: list[MvnoOut] = Field(description="M78 (72.3): a region each, where there is a host")
    cities: list[CityNetworkOut] = Field(description="M78 (72.4): cities a network can start in")
    site_civil_cents: float = Field(description="A new site's mast, power and backhaul now")
    fibre_home_cents: float = Field(description="Fibre a home passed now")
    cable_km_cents: float = Field(description="A subsea cable a km now")
    has_own_equipment: bool
    sizes: dict[str, list[int]] = Field(description="Facility kind -> the sizes it comes in")


class TelecomActionOut(BaseModel):
    telecom: TelecomScreenOut
    energy: EnergyOut
    unread_inbox: int


class TowersIn(BaseModel):
    region: str
    sites: int
    generation: str
    vendor: str
    city: str | None = None


class RadiosIn(BaseModel):
    region: str
    sites: int
    generation: str
    vendor: str


class FibreIn(BaseModel):
    region: str
    homes: int = Field(description="Thousands of homes passed")
    city: str | None = None


class CableIn(BaseModel):
    name: str
    regions: list[str]
    km: float
    tbps: int


class SpectrumBidIn(BaseModel):
    blocks: int
    limit_cents: int = Field(description="The most you pay a block")


class ReplaceRadiosIn(BaseModel):
    vendor: str
    sites: int


class MvnoIn(BaseModel):
    host_id: int


class CityLeaseIn(BaseModel):
    band: str


class LineSettingIn(BaseModel):
    zero_rating: bool = False
    satellite_partner: bool = False


RegionNetworkOut.model_rebuild()
