"""Immutable game state. Cash is never a field: it is derived from ledger balances (ADR-0003)."""

from __future__ import annotations

import dataclasses
import threading
from bisect import bisect_left
from collections import OrderedDict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from itertools import pairwise
from operator import attrgetter
from types import MappingProxyType
from typing import Any, Final, TypedDict, Unpack, overload

from simcore.kernel.money import Cents
from simcore.state import CoreState, SubStateRegistry, SubStateSpec
from simcore.state import SaveMeta as CoreMeta

from tst.sim.automation.models import (
    AreaDecision,
    AreaOwner,
    HeadcountTarget,
    SuccessionState,
)
from tst.sim.calendar import HISTORY_START_TURN, turn_to_ym
from tst.sim.commodities.models import CommodityDeal
from tst.sim.contracts.models import FoundryContract, Relation
from tst.sim.dynasty.models import DynastyState
from tst.sim.equipment.models import (
    Delivery,
    FabTools,
    OwnTools,
    Programme,
    SupplierYear,
    ToolOrder,
    ToolStock,
)
from tst.sim.errors import GroupDataError
from tst.sim.events.models import GameEvent, Modifier, QueuedEvent, Storyline
from tst.sim.exploration.models import DeskStudy, GeoBlock, Hole, Project, SupplierLicence
from tst.sim.fabs.models import Fab
from tst.sim.facilities.models import Facility, GoodMonth, Outage, SupplyContract
from tst.sim.family.models import PARTNER, Family, FamilyMember
from tst.sim.finance.board_models import BoardState
from tst.sim.finance.macro import MacroMonth
from tst.sim.finance.models import (
    BoardSeat,
    CapEntry,
    FundingRound,
    GameOutcome,
    Loan,
    OptionGrant,
    Safe,
    TermSheet,
)
from tst.sim.finserv.models import FinservState
from tst.sim.founder.investing_models import (
    AngelStake,
    FamilyOffice,
    IndexPoint,
    NetworkEntry,
    PersonalTrade,
    PublicHolding,
    StartupRound,
    WealthPoint,
)
from tst.sim.founder.models import Foundation, FounderLife, Influence, PersonalEntry
from tst.sim.fx.models import FxState
from tst.sim.geo.models import (
    MarketingSplit,
    Office,
    ProductRegion,
    RegionalMarket,
    RegionalSegment,
)
from tst.sim.geopolitics.models import (
    EntityListing,
    Exit,
    Licence,
    Notice,
    SeededRule,
    Site,
    Suspension,
    TensionMonth,
    Variant,
)
from tst.sim.government.models import (
    Bid,
    Contract,
    ControlledProduct,
    DefenceRecord,
    FacilityClearance,
    GovernmentWorld,
    Protest,
    Tender,
)
from tst.sim.government.models import Clearance as GovClearance
from tst.sim.group.models import (
    EQUITY_ENDS,
    FULL_STAKE_BP,
    GroupListing,
    GroupMember,
    GroupPitch,
    Holding,
    Mandate,
    Ownership,
    PersonalStake,
    Stake,
    TransferFlow,
)
from tst.sim.hardware.models import ProductionContract, ProductionMonth
from tst.sim.hiring.models import Candidate, NextIds, Offer, PersonState, Search
from tst.sim.ledger import CASH, LedgerBalances, account_balance
from tst.sim.markets_public.models import (
    Ceo,
    CeoDecision,
    Guidance,
    Listing,
    PublicCompany,
    ShareMonth,
)
from tst.sim.media.models import MediaState
from tst.sim.medical.models import (
    Adoption,
    Clearance,
    Coverage,
    Design,
    Drift,
    Inspection,
    PlantQuality,
    Recall,
    Study,
    Submission,
)
from tst.sim.mining.models import Mine, MineDeal, RivalBid
from tst.sim.mna.models import AcquiredPerson, Acquisition, Deal, RivalListing, TargetFile
from tst.sim.modes.models import (
    CompanyScore,
    GameMode,
    QuarterMark,
    Ranking,
    Venture,
    world_start_turn,
)
from tst.sim.org.models import (
    Authority,
    ExecDecision,
    ExecSeat,
    HiringPlan,
    OrgUnit,
    Pitch,
    PitchPolicy,
    Proposal,
    WorkPolicy,
)
from tst.sim.people.careers import CareersState
from tst.sim.people.models import Employment, Person, RevealState
from tst.sim.people.relationships import Relationship
from tst.sim.pharma import models as pharma
from tst.sim.platforms.models import (
    DeviceRun,
    OpenSource,
    Platform,
    PlatformListing,
    PlatformRegion,
    ProductStandard,
    Review,
    RivalStore,
    Standard,
)
from tst.sim.power.models import (
    GridOutage,
    Plant,
    PowerMonth,
    PowerWorld,
    Ppa,
    QueueEntry,
    RegionPath,
)
from tst.sim.press.models import (
    Credibility,
    Departure,
    Feud,
    PressMoment,
    Promise,
    Statement,
)
from tst.sim.products.models import MarketSegment, Product, ProductSegment
from tst.sim.refining.models import OwnSupply, Refinery, RefiningDeal
from tst.sim.regulation.models import (
    Case,
    Designation,
    DesignationWarning,
    Duty,
    Order,
    Watch,
)
from tst.sim.research.models import (
    EraArrival,
    EraWindow,
    License,
    ResearchLead,
    ResearchProject,
)
from tst.sim.rivals.models import (
    CHAIN_KEY,
    FreeAgent,
    PoachApproach,
    RivalEffect,
    RivalMove,
    SegmentShare,
    WorkforcePool,
)
from tst.sim.rivals.strategy.models import StrategyState
from tst.sim.robotics.models import (
    Depot,
    HumanoidSpec,
    PlantAutomation,
    RoboIncident,
    RoboticsWorld,
    Zone,
    ZoneMonth,
)
from tst.sim.scaleview.models import ScaleState
from tst.sim.space.models import SpaceState
from tst.sim.talent.models import TalentState
from tst.sim.telecom.models import TelecomState
from tst.sim.vehicles.models import (
    CellLot,
    CellPlant,
    ChargingNetwork,
    Incident,
    VehicleMonth,
    VehicleSpec,
    VehicleWorld,
)
from tst.sim.world.models import (
    ChainCompany,
    ChinaLag,
    RegionCycle,
    RivalDeal,
    RivalMandate,
    WorldBid,
    WorldFacility,
    WorldGood,
    WorldNews,
    WorldOfftake,
)

_ID = attrgetter("id")  # sort key of id-sorted collections (C speed for bisect)
_REVEAL_KEY = attrgetter("observer_company_id", "person_id")  # reveals' sort key (M30)
_PERSON_ID = attrgetter("person_id")
_KEY = attrgetter("key")
_MARKET_KEY = attrgetter("category", "segment")
_REGIONAL_KEY = attrgetter("category", "segment", "region")
_COMPANY_ID = attrgetter("company_id")  # M45: the indexed lookups' keys
_PRODUCT_ID = attrgetter("product_id")
_PRODUCT_SEGMENT = attrgetter("product_id", "segment")
_PRODUCT_REGION = attrgetter("product_id", "region")


# relationship_map's memo: the tuple is kept with its map, so an id is never reused while cached
_REL_MAPS: dict[int, tuple[tuple[Relationship, ...], Mapping[tuple[int, int], Relationship]]] = {}
_REL_MAPS_KEPT: Final = 4  # tunable-exempt: memo size (the turn's old and new tuples)
# tunable-exempt: the root's own window starts before the earliest start (M50: before -24)
_BEFORE_TIME: Final = HISTORY_START_TURN - 1


@dataclass(frozen=True, slots=True)
class SaveMeta:
    name: str
    master_seed: int
    scenario_id: str
    difficulty: str
    game_state: GameOutcome = "active"  # ADR-0018 section 4
    ended_turn: int | None = None


@dataclass(frozen=True, slots=True)
class CompanyState:
    id: int
    name: str
    is_player: bool
    stage: int  # spec section 3: 0 solo founder .. 5 conglomerate
    founded_turn: int
    mission: tuple[str, ...] = ()  # two interests.yaml keys (formulas.md section 7)
    work_policy: WorkPolicy = "office"  # the company root's policy (formulas.md 13.9)
    root_product_id: int | None = None  # the product the root's members work on (11.3, M3)
    arr_milestone_cents: int = 0  # highest ARR milestone announced in the inbox (M3a)
    mrr_history: tuple[int, ...] = ()  # MRR at the last month ends, oldest first (M4, 14.3)
    insolvent_months: int = 0  # consecutive month ends with cash < 0 after phase 7 (14.7)
    # (stage, turn) each time a stage was reached, oldest first; new games start with the
    # starting stage at the founding turn; saves from before M4b may lack earlier stages (M4b)
    stage_history: tuple[tuple[int, int], ...] = ()
    # Rivals (M5, formulas.md 15): personality key; the builder pool's skill d and the
    # margin its staff is sized for (incumbents); startups are founded in play.
    personality: str | None = None
    builder_skill: float | None = None
    target_margin_bp: int | None = None
    is_startup: bool = False
    failed_turn: int | None = None  # a rival that went bankrupt (15.1, 14.7)
    last_raise_turn: int | None = None  # a startup's last funding attempt (15.4)
    # M10 (20.3): the player's operating result and burn at the last month ends, oldest
    # first, for covenants and the bank loan's gate.
    op_history: tuple[int, ...] = ()
    burn_history: tuple[int, ...] = ()
    hq_city: str | None = None  # cities.yaml key; None = geo.default_hq_city (M9, 19.1)
    # A rival's stable identity for its RNG keys (ADR-0013 amendment, M12a): (0, index) for
    # an incumbent and (1, index) for a scheduled entrant, by position in incumbents.yaml or
    # entrants.yaml; (2, category_index, n) for the nth startup founded in a category.
    # Empty for the player and for rivals of saves made before M12a (keyed by company id).
    rival_key: tuple[int, ...] = ()
    # M14 (28.5, ADR-0020): the company that owns this one as a kept brand; None otherwise
    parent_id: int | None = None
    # M15a (formulas.md 30.7 V5): a rival startup's first month of its current run below
    # rivals.startup.small_staff people; None while it has that many
    small_since_turn: int | None = None

    @property
    def is_rival(self) -> bool:
        return not self.is_player

    @property
    def is_chain(self) -> bool:
        """A chain company (M28, 41.1): a miner, refiner, gas company or foundry from 2026."""
        return self.rival_key[:1] == (CHAIN_KEY,)

    @property
    def alive(self) -> bool:
        return self.failed_turn is None


def reach_stage(company: CompanyState, stage: int, turn: int) -> CompanyState:
    """The company at `stage`, recording the turn it got there (M4b)."""
    if stage == company.stage:
        return company
    return replace(company, stage=stage, stage_history=(*company.stage_history, (stage, turn)))


def stage_since(company: CompanyState) -> int | None:
    """The turn the current stage was reached; None when a pre-M4b save did not record it."""
    for stage, turn in reversed(company.stage_history):
        if stage == company.stage:
            return turn
    return None


# --- GameState's sub-states (M56, SC-3; sim-core SC-0003) -----------------------------
# GameState is a sim-core CoreState: its 224 fields after the turn live in 45 frozen groups,
# registered as sub-states (SUBSTATES). Reads go through typed properties, writes through
# `replace` (below), which routes each change to its group. The fields keep their recorded
# order (STATE_FIELDS), which M30's digest reads (tst.balance.m30, decision 3).


@dataclass(frozen=True, slots=True)
class SaveSub:
    """GameState's `save` sub-state (M56)."""

    save_meta: SaveMeta = field(default_factory=lambda: SaveMeta("", 0, "", ""))


@dataclass(frozen=True, slots=True)
class CompaniesSub:
    """GameState's `companies` sub-state (M56)."""

    companies: tuple[CompanyState, ...] = ()


@dataclass(frozen=True, slots=True)
class PeopleSub:
    """GameState's `people` sub-state (M56)."""

    people: tuple[Person, ...] = ()
    employments: tuple[Employment, ...] = ()
    reveals: tuple[RevealState, ...] = ()
    searches: tuple[Search, ...] = ()
    candidates: tuple[Candidate, ...] = ()
    offers: tuple[Offer, ...] = ()
    person_states: tuple[PersonState, ...] = ()


@dataclass(frozen=True, slots=True)
class OrgSub:
    """GameState's `org` sub-state (M56)."""

    units: tuple[OrgUnit, ...] = ()
    plans: tuple[HiringPlan, ...] = ()


@dataclass(frozen=True, slots=True)
class ProductsSub:
    """GameState's `products` sub-state (M56)."""

    products: tuple[Product, ...] = ()
    product_segments: tuple[ProductSegment, ...] = ()
    markets: tuple[MarketSegment, ...] = ()


@dataclass(frozen=True, slots=True)
class FinanceSub:
    """GameState's `finance` sub-state (M56)."""

    cap_entries: tuple[CapEntry, ...] = ()
    grants: tuple[OptionGrant, ...] = ()
    safes: tuple[Safe, ...] = ()
    rounds: tuple[FundingRound, ...] = ()
    term_sheets: tuple[TermSheet, ...] = ()
    seats: tuple[BoardSeat, ...] = ()


@dataclass(frozen=True, slots=True)
class RivalsSub:
    """GameState's `rivals` sub-state (M56)."""

    pools: tuple[WorkforcePool, ...] = ()
    rival_effects: tuple[RivalEffect, ...] = ()
    rival_moves: tuple[RivalMove, ...] = ()
    approaches: tuple[PoachApproach, ...] = ()
    segment_shares: tuple[SegmentShare, ...] = ()
    free_agents: tuple[FreeAgent, ...] = ()


@dataclass(frozen=True, slots=True)
class EventsSub:
    """GameState's `events` sub-state (M56)."""

    relationships: tuple[Relationship, ...] = ()
    events: tuple[GameEvent, ...] = ()
    storylines: tuple[Storyline, ...] = ()
    queued: tuple[QueuedEvent, ...] = ()
    modifiers: tuple[Modifier, ...] = ()


@dataclass(frozen=True, slots=True)
class ExecutivesSub:
    """GameState's `executives` sub-state (M56)."""

    exec_seats: tuple[ExecSeat, ...] = ()
    authorities: tuple[Authority, ...] = ()
    exec_decisions: tuple[ExecDecision, ...] = ()
    proposals: tuple[Proposal, ...] = ()
    pitches: tuple[Pitch, ...] = ()
    pitch_policies: tuple[PitchPolicy, ...] = ()


@dataclass(frozen=True, slots=True)
class AutomationSub:
    """GameState's `automation` sub-state (M56)."""

    area_owners: tuple[AreaOwner, ...] = ()
    area_decisions: tuple[AreaDecision, ...] = ()
    headcount_targets: tuple[HeadcountTarget, ...] = ()


@dataclass(frozen=True, slots=True)
class MacroSub:
    """GameState's `macro` sub-state (M56)."""

    macro: MacroMonth | None = None
    loans: tuple[Loan, ...] = ()


@dataclass(frozen=True, slots=True)
class RegionsSub:
    """GameState's `regions` sub-state (M56)."""

    offices: tuple[Office, ...] = ()
    regional_markets: tuple[RegionalMarket, ...] = ()
    product_regions: tuple[ProductRegion, ...] = ()
    marketing_splits: tuple[MarketingSplit, ...] = ()
    regional_segments: tuple[RegionalSegment, ...] = ()


@dataclass(frozen=True, slots=True)
class FacilitiesSub:
    """GameState's `facilities` sub-state (M56)."""

    facilities: tuple[Facility, ...] = ()
    supply: tuple[GoodMonth, ...] = ()
    contracts: tuple[SupplyContract, ...] = ()
    outages: tuple[Outage, ...] = ()


@dataclass(frozen=True, slots=True)
class ResearchSub:
    """GameState's `research` sub-state (M56)."""

    research_leads: tuple[ResearchLead, ...] = ()
    research_projects: tuple[ResearchProject, ...] = ()
    era_arrivals: tuple[EraArrival, ...] = ()
    era_windows: tuple[EraWindow, ...] = ()
    licenses: tuple[License, ...] = ()


@dataclass(frozen=True, slots=True)
class ProductionSub:
    """GameState's `production` sub-state (M56)."""

    production_contracts: tuple[ProductionContract, ...] = ()
    production: tuple[ProductionMonth, ...] = ()


@dataclass(frozen=True, slots=True)
class PublicSub:
    """GameState's `public` sub-state (M56)."""

    listings: tuple[Listing, ...] = ()
    public_companies: tuple[PublicCompany, ...] = ()
    guidance: tuple[Guidance, ...] = ()
    share_months: tuple[ShareMonth, ...] = ()
    ceos: tuple[Ceo, ...] = ()
    ceo_decisions: tuple[CeoDecision, ...] = ()


@dataclass(frozen=True, slots=True)
class MnaSub:
    """GameState's `mna` sub-state (M56)."""

    rival_listings: tuple[RivalListing, ...] = ()
    target_files: tuple[TargetFile, ...] = ()
    deals: tuple[Deal, ...] = ()
    acquisitions: tuple[Acquisition, ...] = ()
    acquired_people: tuple[AcquiredPerson, ...] = ()


@dataclass(frozen=True, slots=True)
class PressSub:
    """GameState's `press` sub-state (M56)."""

    press_moments: tuple[PressMoment, ...] = ()
    promises: tuple[Promise, ...] = ()
    credibility: tuple[Credibility, ...] = ()
    feuds: tuple[Feud, ...] = ()
    statements: tuple[Statement, ...] = ()
    departures: tuple[Departure, ...] = ()


@dataclass(frozen=True, slots=True)
class ModesSub:
    """GameState's `modes` sub-state (M56)."""

    scores: tuple[CompanyScore, ...] = ()
    mode: GameMode | None = None
    rankings: tuple[Ranking, ...] = ()
    quarter_marks: tuple[QuarterMark, ...] = ()
    ventures: tuple[Venture, ...] = ()


@dataclass(frozen=True, slots=True)
class FounderSub:
    """GameState's `founder` sub-state (M56)."""

    founder_lives: tuple[FounderLife, ...] = ()
    personal_book: tuple[PersonalEntry, ...] = ()
    foundations: tuple[Foundation, ...] = ()
    influence: tuple[Influence, ...] = ()


@dataclass(frozen=True, slots=True)
class InvestingSub:
    """GameState's `investing` sub-state (M56)."""

    startup_rounds: tuple[StartupRound, ...] = ()
    angel_stakes: tuple[AngelStake, ...] = ()
    public_holdings: tuple[PublicHolding, ...] = ()
    personal_trades: tuple[PersonalTrade, ...] = ()
    family_offices: tuple[FamilyOffice, ...] = ()
    wealth_points: tuple[WealthPoint, ...] = ()
    market_index: tuple[IndexPoint, ...] = ()
    network: tuple[NetworkEntry, ...] = ()


@dataclass(frozen=True, slots=True)
class GroupSub:
    """GameState's `group` sub-state (M56)."""

    ownerships: tuple[Ownership, ...] = ()
    holdings: tuple[Holding, ...] = ()
    stakes: tuple[Stake, ...] = ()
    mandates: tuple[Mandate, ...] = ()
    group_pitches: tuple[GroupPitch, ...] = ()
    group_listings: tuple[GroupListing, ...] = ()
    personal_stakes: tuple[PersonalStake, ...] = ()
    transfer_flows: tuple[TransferFlow, ...] = ()
    commodity_deals: tuple[CommodityDeal, ...] = ()


@dataclass(frozen=True, slots=True)
class ExplorationSub:
    """GameState's `exploration` sub-state (M56)."""

    geo_blocks: tuple[GeoBlock, ...] = ()
    supplier_licences: tuple[SupplierLicence, ...] = ()
    desk_studies: tuple[DeskStudy, ...] = ()
    projects: tuple[Project, ...] = ()
    holes: tuple[Hole, ...] = ()


@dataclass(frozen=True, slots=True)
class RefiningSub:
    """GameState's `refining` sub-state (M56)."""

    refineries: tuple[Refinery, ...] = ()
    refining_deals: tuple[RefiningDeal, ...] = ()
    own_supply: tuple[OwnSupply, ...] = ()


@dataclass(frozen=True, slots=True)
class FabsSub:
    """GameState's `fabs` sub-state (M56)."""

    fabs: tuple[Fab, ...] = ()
    relations: tuple[Relation, ...] = ()
    foundry_contracts: tuple[FoundryContract, ...] = ()


@dataclass(frozen=True, slots=True)
class MiningSub:
    """GameState's `mining` sub-state (M56)."""

    mines: tuple[Mine, ...] = ()
    mine_deals: tuple[MineDeal, ...] = ()
    rival_bids: tuple[RivalBid, ...] = ()


@dataclass(frozen=True, slots=True)
class GeopoliticsSub:
    """GameState's `geopolitics` sub-state (M56)."""

    tension: tuple[TensionMonth, ...] = ()
    seeded_rules: tuple[SeededRule, ...] = ()
    suspensions: tuple[Suspension, ...] = ()
    licences: tuple[Licence, ...] = ()
    variants: tuple[Variant, ...] = ()
    entity_listings: tuple[EntityListing, ...] = ()
    sites: tuple[Site, ...] = ()
    exits: tuple[Exit, ...] = ()
    geo_notices: tuple[Notice, ...] = ()


@dataclass(frozen=True, slots=True)
class WorldSub:
    """GameState's `world` sub-state (M56)."""

    chain_companies: tuple[ChainCompany, ...] = ()
    world_facilities: tuple[WorldFacility, ...] = ()
    world_goods: tuple[WorldGood, ...] = ()
    region_cycles: tuple[RegionCycle, ...] = ()
    world_news: tuple[WorldNews, ...] = ()
    rival_deals: tuple[RivalDeal, ...] = ()
    rival_mandates: tuple[RivalMandate, ...] = ()
    world_offtakes: tuple[WorldOfftake, ...] = ()
    world_bids: tuple[WorldBid, ...] = ()
    china_lags: tuple[ChinaLag, ...] = ()


@dataclass(frozen=True, slots=True)
class FamilySub:
    """GameState's `family` sub-state (M56)."""

    family: Family | None = None
    family_members: tuple[FamilyMember, ...] = ()


@dataclass(frozen=True, slots=True)
class PlatformsSub:
    """GameState's `platforms` sub-state (M56)."""

    platforms: tuple[Platform, ...] = ()
    platform_regions: tuple[PlatformRegion, ...] = ()
    device_runs: tuple[DeviceRun, ...] = ()
    platform_listings: tuple[PlatformListing, ...] = ()
    platform_reviews: tuple[Review, ...] = ()
    open_sources: tuple[OpenSource, ...] = ()
    standards: tuple[Standard, ...] = ()
    product_standards: tuple[ProductStandard, ...] = ()
    steering_products: tuple[int, ...] = ()
    rival_stores: tuple[RivalStore, ...] = ()


@dataclass(frozen=True, slots=True)
class PowerSub:
    """GameState's `power` sub-state (M56)."""

    plants: tuple[Plant, ...] = ()
    ppas: tuple[Ppa, ...] = ()
    grid_queue: tuple[QueueEntry, ...] = ()
    power_months: tuple[PowerMonth, ...] = ()
    grid_outages: tuple[GridOutage, ...] = ()
    region_paths: tuple[RegionPath, ...] = ()
    power_world: PowerWorld = field(default_factory=PowerWorld)


@dataclass(frozen=True, slots=True)
class RegulationSub:
    """GameState's `regulation` sub-state (M56)."""

    designations: tuple[Designation, ...] = ()
    designation_warnings: tuple[DesignationWarning, ...] = ()
    duties: tuple[Duty, ...] = ()
    reg_cases: tuple[Case, ...] = ()
    reg_watches: tuple[Watch, ...] = ()
    reg_orders: tuple[Order, ...] = ()
    reg_turnover: tuple[tuple[int, tuple[int, ...]], ...] = ()


@dataclass(frozen=True, slots=True)
class EquipmentSub:
    """GameState's `equipment` sub-state (M56)."""

    tool_orders: tuple[ToolOrder, ...] = ()
    tool_deliveries: tuple[Delivery, ...] = ()
    supplier_years: tuple[SupplierYear, ...] = ()
    tool_stock: tuple[ToolStock, ...] = ()
    programmes: tuple[Programme, ...] = ()
    own_tools: tuple[OwnTools, ...] = ()
    fab_tools: tuple[FabTools, ...] = ()


@dataclass(frozen=True, slots=True)
class VehiclesSub:
    """GameState's `vehicles` sub-state (M56)."""

    vehicle_specs: tuple[VehicleSpec, ...] = ()
    cell_plants: tuple[CellPlant, ...] = ()
    charging_networks: tuple[ChargingNetwork, ...] = ()
    cell_lots: tuple[CellLot, ...] = ()
    vehicle_months: tuple[VehicleMonth, ...] = ()
    incidents: tuple[Incident, ...] = ()
    vehicle_world: VehicleWorld = field(default_factory=VehicleWorld)


@dataclass(frozen=True, slots=True)
class MedicalSub:
    """GameState's `medical` sub-state (M56)."""

    med_designs: tuple[Design, ...] = ()
    med_submissions: tuple[Submission, ...] = ()
    med_clearances: tuple[Clearance, ...] = ()
    med_studies: tuple[Study, ...] = ()
    med_coverage: tuple[Coverage, ...] = ()
    med_adoption: tuple[Adoption, ...] = ()
    plant_quality: tuple[PlantQuality, ...] = ()
    med_inspections: tuple[Inspection, ...] = ()
    med_recalls: tuple[Recall, ...] = ()
    med_drift: tuple[Drift, ...] = ()


@dataclass(frozen=True, slots=True)
class DynastySub:
    """GameState's `dynasty` sub-state (M56)."""

    dynasty: DynastyState | None = None


@dataclass(frozen=True, slots=True)
class RoboticsSub:
    """GameState's `robotics` sub-state (M56)."""

    plant_automations: tuple[PlantAutomation, ...] = ()
    humanoid_specs: tuple[HumanoidSpec, ...] = ()
    zones: tuple[Zone, ...] = ()
    depots: tuple[Depot, ...] = ()
    zone_months: tuple[ZoneMonth, ...] = ()
    robo_incidents: tuple[RoboIncident, ...] = ()
    robotics_world: RoboticsWorld = field(default_factory=RoboticsWorld)


@dataclass(frozen=True, slots=True)
class PharmaSub:
    """GameState's `pharma` sub-state (M56)."""

    pharma_programmes: tuple[pharma.Programme, ...] = ()
    pharma_readouts: tuple[pharma.Readout, ...] = ()
    pharma_reviews: tuple[pharma.Review, ...] = ()
    pharma_authorisations: tuple[pharma.Authorisation, ...] = ()
    pharma_drugs: tuple[pharma.Drug, ...] = ()
    pharma_hta: tuple[pharma.Hta, ...] = ()
    pharma_months: tuple[pharma.DrugMonth, ...] = ()
    pharma_seeded: tuple[pharma.SeededDrug, ...] = ()
    pharma_rules: tuple[pharma.Rule, ...] = ()
    pharma_ira: tuple[pharma.IraPick, ...] = ()
    pharma_plants: tuple[pharma.Plant, ...] = ()
    pharma_supply: tuple[pharma.Supply, ...] = ()
    pharma_inspections: tuple[pharma.Inspection, ...] = ()
    pharma_recalls: tuple[pharma.Recall, ...] = ()
    pharma_assets: tuple[pharma.Asset, ...] = ()
    pharma_deals: tuple[pharma.Deal, ...] = ()
    pharma_markets: tuple[pharma.MarketLevel, ...] = ()


@dataclass(frozen=True, slots=True)
class SpaceSub:
    """GameState's `space` sub-state (M56)."""

    space: SpaceState = field(default_factory=SpaceState)


@dataclass(frozen=True, slots=True)
class TelecomSub:
    """GameState's `telecom` sub-state (M56)."""

    telecom: TelecomState = field(default_factory=TelecomState)


@dataclass(frozen=True, slots=True)
class FxSub:
    """GameState's `fx` sub-state (M56)."""

    fx: FxState = field(default_factory=FxState)


@dataclass(frozen=True, slots=True)
class FinservSub:
    """GameState's `finserv` sub-state (M56)."""

    finserv: FinservState = field(default_factory=FinservState)


@dataclass(frozen=True, slots=True)
class MediaSub:
    """GameState's `media` sub-state (M56)."""

    media: MediaState = field(default_factory=MediaState)


@dataclass(frozen=True, slots=True)
class CareersSub:
    """GameState's `careers` sub-state (M63, formulas.md 68)."""

    careers: CareersState = field(default_factory=CareersState)


@dataclass(frozen=True, slots=True)
class GovernmentSub:
    """GameState's `government` sub-state (M56)."""

    tenders: tuple[Tender, ...] = ()
    gov_bids: tuple[Bid, ...] = ()
    protests: tuple[Protest, ...] = ()
    gov_contracts: tuple[Contract, ...] = ()
    clearances: tuple[GovClearance, ...] = ()
    facility_clearances: tuple[FacilityClearance, ...] = ()
    controlled_products: tuple[ControlledProduct, ...] = ()
    defence_records: tuple[DefenceRecord, ...] = ()
    government_world: GovernmentWorld = field(default_factory=GovernmentWorld)


@dataclass(frozen=True, slots=True)
class StrategySub:
    """GameState's `strategy` sub-state (M62, formulas.md 67): rivals' strategies, the
    relations ledger, price wars and copies."""

    rival_strategy: StrategyState = field(default_factory=StrategyState)


@dataclass(frozen=True, slots=True)
class TalentSub:
    """GameState's `talent` sub-state (M70, formulas.md 69): scouts, the pool, reports,
    universities, interns, graduates, employer reputation and training."""

    talent: TalentState = field(default_factory=TalentState)


@dataclass(frozen=True, slots=True)
class SuccessionSub:
    """GameState's `succession` sub-state (M76, formulas.md 70): deputies, areas left without
    an owner or doing nothing, staff by month, and what has been said once."""

    succession: SuccessionState = field(default_factory=SuccessionState)


@dataclass(frozen=True, slots=True)
class ScaleSub:
    """GameState's `scale` sub-state (M78, formulas.md 72): MVNO agreements and the runway
    warnings a parent beside a profitable unit has had."""

    scale: ScaleState = field(default_factory=ScaleState)


@dataclass(frozen=True, slots=True)
class BoardRoomSub:
    """GameState's `board_room` sub-state (M77, formulas.md 71): the board's yearly
    expectations, its requests and its answers."""

    board_room: BoardState = field(default_factory=BoardState)


@dataclass(frozen=True, slots=True)
class IdsSub:
    """GameState's `ids` sub-state (M56)."""

    next_ids: NextIds = field(default_factory=NextIds)


class StateChanges(TypedDict, total=False):
    """The fields `GameState.evolve` may change, typed (M56)."""

    save_meta: SaveMeta
    turn: int
    companies: tuple[CompanyState, ...]
    people: tuple[Person, ...]
    employments: tuple[Employment, ...]
    reveals: tuple[RevealState, ...]
    searches: tuple[Search, ...]
    candidates: tuple[Candidate, ...]
    offers: tuple[Offer, ...]
    person_states: tuple[PersonState, ...]
    units: tuple[OrgUnit, ...]
    plans: tuple[HiringPlan, ...]
    products: tuple[Product, ...]
    product_segments: tuple[ProductSegment, ...]
    markets: tuple[MarketSegment, ...]
    cap_entries: tuple[CapEntry, ...]
    grants: tuple[OptionGrant, ...]
    safes: tuple[Safe, ...]
    rounds: tuple[FundingRound, ...]
    term_sheets: tuple[TermSheet, ...]
    seats: tuple[BoardSeat, ...]
    pools: tuple[WorkforcePool, ...]
    rival_effects: tuple[RivalEffect, ...]
    rival_moves: tuple[RivalMove, ...]
    approaches: tuple[PoachApproach, ...]
    segment_shares: tuple[SegmentShare, ...]
    free_agents: tuple[FreeAgent, ...]
    relationships: tuple[Relationship, ...]
    events: tuple[GameEvent, ...]
    storylines: tuple[Storyline, ...]
    queued: tuple[QueuedEvent, ...]
    modifiers: tuple[Modifier, ...]
    exec_seats: tuple[ExecSeat, ...]
    authorities: tuple[Authority, ...]
    exec_decisions: tuple[ExecDecision, ...]
    proposals: tuple[Proposal, ...]
    pitches: tuple[Pitch, ...]
    pitch_policies: tuple[PitchPolicy, ...]
    area_owners: tuple[AreaOwner, ...]
    area_decisions: tuple[AreaDecision, ...]
    headcount_targets: tuple[HeadcountTarget, ...]
    macro: MacroMonth | None
    loans: tuple[Loan, ...]
    offices: tuple[Office, ...]
    regional_markets: tuple[RegionalMarket, ...]
    product_regions: tuple[ProductRegion, ...]
    marketing_splits: tuple[MarketingSplit, ...]
    regional_segments: tuple[RegionalSegment, ...]
    facilities: tuple[Facility, ...]
    supply: tuple[GoodMonth, ...]
    contracts: tuple[SupplyContract, ...]
    outages: tuple[Outage, ...]
    research_leads: tuple[ResearchLead, ...]
    research_projects: tuple[ResearchProject, ...]
    era_arrivals: tuple[EraArrival, ...]
    era_windows: tuple[EraWindow, ...]
    licenses: tuple[License, ...]
    production_contracts: tuple[ProductionContract, ...]
    production: tuple[ProductionMonth, ...]
    listings: tuple[Listing, ...]
    public_companies: tuple[PublicCompany, ...]
    guidance: tuple[Guidance, ...]
    share_months: tuple[ShareMonth, ...]
    ceos: tuple[Ceo, ...]
    ceo_decisions: tuple[CeoDecision, ...]
    rival_listings: tuple[RivalListing, ...]
    target_files: tuple[TargetFile, ...]
    deals: tuple[Deal, ...]
    acquisitions: tuple[Acquisition, ...]
    acquired_people: tuple[AcquiredPerson, ...]
    press_moments: tuple[PressMoment, ...]
    promises: tuple[Promise, ...]
    credibility: tuple[Credibility, ...]
    feuds: tuple[Feud, ...]
    statements: tuple[Statement, ...]
    departures: tuple[Departure, ...]
    scores: tuple[CompanyScore, ...]
    mode: GameMode | None
    rankings: tuple[Ranking, ...]
    quarter_marks: tuple[QuarterMark, ...]
    ventures: tuple[Venture, ...]
    founder_lives: tuple[FounderLife, ...]
    personal_book: tuple[PersonalEntry, ...]
    foundations: tuple[Foundation, ...]
    influence: tuple[Influence, ...]
    startup_rounds: tuple[StartupRound, ...]
    angel_stakes: tuple[AngelStake, ...]
    public_holdings: tuple[PublicHolding, ...]
    personal_trades: tuple[PersonalTrade, ...]
    family_offices: tuple[FamilyOffice, ...]
    wealth_points: tuple[WealthPoint, ...]
    market_index: tuple[IndexPoint, ...]
    network: tuple[NetworkEntry, ...]
    ownerships: tuple[Ownership, ...]
    holdings: tuple[Holding, ...]
    stakes: tuple[Stake, ...]
    mandates: tuple[Mandate, ...]
    group_pitches: tuple[GroupPitch, ...]
    group_listings: tuple[GroupListing, ...]
    personal_stakes: tuple[PersonalStake, ...]
    transfer_flows: tuple[TransferFlow, ...]
    commodity_deals: tuple[CommodityDeal, ...]
    geo_blocks: tuple[GeoBlock, ...]
    supplier_licences: tuple[SupplierLicence, ...]
    desk_studies: tuple[DeskStudy, ...]
    projects: tuple[Project, ...]
    holes: tuple[Hole, ...]
    refineries: tuple[Refinery, ...]
    refining_deals: tuple[RefiningDeal, ...]
    own_supply: tuple[OwnSupply, ...]
    fabs: tuple[Fab, ...]
    relations: tuple[Relation, ...]
    foundry_contracts: tuple[FoundryContract, ...]
    mines: tuple[Mine, ...]
    mine_deals: tuple[MineDeal, ...]
    rival_bids: tuple[RivalBid, ...]
    tension: tuple[TensionMonth, ...]
    seeded_rules: tuple[SeededRule, ...]
    suspensions: tuple[Suspension, ...]
    licences: tuple[Licence, ...]
    variants: tuple[Variant, ...]
    entity_listings: tuple[EntityListing, ...]
    sites: tuple[Site, ...]
    exits: tuple[Exit, ...]
    geo_notices: tuple[Notice, ...]
    chain_companies: tuple[ChainCompany, ...]
    world_facilities: tuple[WorldFacility, ...]
    world_goods: tuple[WorldGood, ...]
    region_cycles: tuple[RegionCycle, ...]
    world_news: tuple[WorldNews, ...]
    rival_deals: tuple[RivalDeal, ...]
    rival_mandates: tuple[RivalMandate, ...]
    world_offtakes: tuple[WorldOfftake, ...]
    world_bids: tuple[WorldBid, ...]
    china_lags: tuple[ChinaLag, ...]
    family: Family | None
    family_members: tuple[FamilyMember, ...]
    platforms: tuple[Platform, ...]
    platform_regions: tuple[PlatformRegion, ...]
    device_runs: tuple[DeviceRun, ...]
    platform_listings: tuple[PlatformListing, ...]
    platform_reviews: tuple[Review, ...]
    open_sources: tuple[OpenSource, ...]
    standards: tuple[Standard, ...]
    product_standards: tuple[ProductStandard, ...]
    steering_products: tuple[int, ...]
    rival_stores: tuple[RivalStore, ...]
    plants: tuple[Plant, ...]
    ppas: tuple[Ppa, ...]
    grid_queue: tuple[QueueEntry, ...]
    power_months: tuple[PowerMonth, ...]
    grid_outages: tuple[GridOutage, ...]
    region_paths: tuple[RegionPath, ...]
    power_world: PowerWorld
    designations: tuple[Designation, ...]
    designation_warnings: tuple[DesignationWarning, ...]
    duties: tuple[Duty, ...]
    reg_cases: tuple[Case, ...]
    reg_watches: tuple[Watch, ...]
    reg_orders: tuple[Order, ...]
    reg_turnover: tuple[tuple[int, tuple[int, ...]], ...]
    tool_orders: tuple[ToolOrder, ...]
    tool_deliveries: tuple[Delivery, ...]
    supplier_years: tuple[SupplierYear, ...]
    tool_stock: tuple[ToolStock, ...]
    programmes: tuple[Programme, ...]
    own_tools: tuple[OwnTools, ...]
    fab_tools: tuple[FabTools, ...]
    vehicle_specs: tuple[VehicleSpec, ...]
    cell_plants: tuple[CellPlant, ...]
    charging_networks: tuple[ChargingNetwork, ...]
    cell_lots: tuple[CellLot, ...]
    vehicle_months: tuple[VehicleMonth, ...]
    incidents: tuple[Incident, ...]
    vehicle_world: VehicleWorld
    med_designs: tuple[Design, ...]
    med_submissions: tuple[Submission, ...]
    med_clearances: tuple[Clearance, ...]
    med_studies: tuple[Study, ...]
    med_coverage: tuple[Coverage, ...]
    med_adoption: tuple[Adoption, ...]
    plant_quality: tuple[PlantQuality, ...]
    med_inspections: tuple[Inspection, ...]
    med_recalls: tuple[Recall, ...]
    med_drift: tuple[Drift, ...]
    dynasty: DynastyState | None
    plant_automations: tuple[PlantAutomation, ...]
    humanoid_specs: tuple[HumanoidSpec, ...]
    zones: tuple[Zone, ...]
    depots: tuple[Depot, ...]
    zone_months: tuple[ZoneMonth, ...]
    robo_incidents: tuple[RoboIncident, ...]
    robotics_world: RoboticsWorld
    pharma_programmes: tuple[pharma.Programme, ...]
    pharma_readouts: tuple[pharma.Readout, ...]
    pharma_reviews: tuple[pharma.Review, ...]
    pharma_authorisations: tuple[pharma.Authorisation, ...]
    pharma_drugs: tuple[pharma.Drug, ...]
    pharma_hta: tuple[pharma.Hta, ...]
    pharma_months: tuple[pharma.DrugMonth, ...]
    pharma_seeded: tuple[pharma.SeededDrug, ...]
    pharma_rules: tuple[pharma.Rule, ...]
    pharma_ira: tuple[pharma.IraPick, ...]
    pharma_plants: tuple[pharma.Plant, ...]
    pharma_supply: tuple[pharma.Supply, ...]
    pharma_inspections: tuple[pharma.Inspection, ...]
    pharma_recalls: tuple[pharma.Recall, ...]
    pharma_assets: tuple[pharma.Asset, ...]
    pharma_deals: tuple[pharma.Deal, ...]
    pharma_markets: tuple[pharma.MarketLevel, ...]
    space: SpaceState
    telecom: TelecomState
    fx: FxState
    finserv: FinservState
    media: MediaState
    careers: CareersState
    tenders: tuple[Tender, ...]
    gov_bids: tuple[Bid, ...]
    protests: tuple[Protest, ...]
    gov_contracts: tuple[Contract, ...]
    clearances: tuple[GovClearance, ...]
    facility_clearances: tuple[FacilityClearance, ...]
    controlled_products: tuple[ControlledProduct, ...]
    defence_records: tuple[DefenceRecord, ...]
    government_world: GovernmentWorld
    next_ids: NextIds
    rival_strategy: StrategyState  # M62
    talent: TalentState  # M70
    succession: SuccessionState  # M76
    scale: ScaleState  # M78
    board_room: BoardState  # M77


@dataclass(frozen=True, slots=True, init=False)
class GameState(CoreState):
    """The whole game (M56: a sim-core CoreState with TST's fields as registered sub-states).

    `turn` is CoreState's; `meta` is derived from `save_meta` and `mode` (core_meta). Every
    other field is a property of its group, `_g_<group>`, mirrored from `subs`."""

    _g_save: SaveSub = field(init=False, repr=False, compare=False)
    _g_companies: CompaniesSub = field(init=False, repr=False, compare=False)
    _g_people: PeopleSub = field(init=False, repr=False, compare=False)
    _g_org: OrgSub = field(init=False, repr=False, compare=False)
    _g_products: ProductsSub = field(init=False, repr=False, compare=False)
    _g_finance: FinanceSub = field(init=False, repr=False, compare=False)
    _g_rivals: RivalsSub = field(init=False, repr=False, compare=False)
    _g_events: EventsSub = field(init=False, repr=False, compare=False)
    _g_executives: ExecutivesSub = field(init=False, repr=False, compare=False)
    _g_automation: AutomationSub = field(init=False, repr=False, compare=False)
    _g_macro: MacroSub = field(init=False, repr=False, compare=False)
    _g_regions: RegionsSub = field(init=False, repr=False, compare=False)
    _g_facilities: FacilitiesSub = field(init=False, repr=False, compare=False)
    _g_research: ResearchSub = field(init=False, repr=False, compare=False)
    _g_production: ProductionSub = field(init=False, repr=False, compare=False)
    _g_public: PublicSub = field(init=False, repr=False, compare=False)
    _g_mna: MnaSub = field(init=False, repr=False, compare=False)
    _g_press: PressSub = field(init=False, repr=False, compare=False)
    _g_modes: ModesSub = field(init=False, repr=False, compare=False)
    _g_founder: FounderSub = field(init=False, repr=False, compare=False)
    _g_investing: InvestingSub = field(init=False, repr=False, compare=False)
    _g_group: GroupSub = field(init=False, repr=False, compare=False)
    _g_exploration: ExplorationSub = field(init=False, repr=False, compare=False)
    _g_refining: RefiningSub = field(init=False, repr=False, compare=False)
    _g_fabs: FabsSub = field(init=False, repr=False, compare=False)
    _g_mining: MiningSub = field(init=False, repr=False, compare=False)
    _g_geopolitics: GeopoliticsSub = field(init=False, repr=False, compare=False)
    _g_world: WorldSub = field(init=False, repr=False, compare=False)
    _g_family: FamilySub = field(init=False, repr=False, compare=False)
    _g_platforms: PlatformsSub = field(init=False, repr=False, compare=False)
    _g_power: PowerSub = field(init=False, repr=False, compare=False)
    _g_regulation: RegulationSub = field(init=False, repr=False, compare=False)
    _g_equipment: EquipmentSub = field(init=False, repr=False, compare=False)
    _g_vehicles: VehiclesSub = field(init=False, repr=False, compare=False)
    _g_medical: MedicalSub = field(init=False, repr=False, compare=False)
    _g_dynasty: DynastySub = field(init=False, repr=False, compare=False)
    _g_robotics: RoboticsSub = field(init=False, repr=False, compare=False)
    _g_pharma: PharmaSub = field(init=False, repr=False, compare=False)
    _g_space: SpaceSub = field(init=False, repr=False, compare=False)
    _g_telecom: TelecomSub = field(init=False, repr=False, compare=False)
    _g_fx: FxSub = field(init=False, repr=False, compare=False)
    _g_finserv: FinservSub = field(init=False, repr=False, compare=False)
    _g_media: MediaSub = field(init=False, repr=False, compare=False)
    _g_careers: CareersSub = field(init=False, repr=False, compare=False)
    _g_government: GovernmentSub = field(init=False, repr=False, compare=False)
    _g_ids: IdsSub = field(init=False, repr=False, compare=False)
    _g_strategy: StrategySub = field(init=False, repr=False, compare=False)  # M62
    _g_talent: TalentSub = field(init=False, repr=False, compare=False)  # M70
    _g_succession: SuccessionSub = field(init=False, repr=False, compare=False)  # M76
    _g_scale: ScaleSub = field(init=False, repr=False, compare=False)  # M78
    _g_board_room: BoardRoomSub = field(init=False, repr=False, compare=False)  # M77
    # M30: values derived from this state (indexes, groups), computed once each. Not part of
    # the state: never compared, saved or passed on by `replace` (a new state starts empty).
    _memo: dict[object, Any] = field(
        default_factory=dict, init=False, repr=False, compare=False, hash=False
    )

    @overload
    def __init__(
        self,
        *,
        save_meta: SaveMeta,
        turn: int,
        companies: tuple[CompanyState, ...],
        people: tuple[Person, ...] = ...,
        employments: tuple[Employment, ...] = ...,
        reveals: tuple[RevealState, ...] = ...,
        searches: tuple[Search, ...] = ...,
        candidates: tuple[Candidate, ...] = ...,
        offers: tuple[Offer, ...] = ...,
        person_states: tuple[PersonState, ...] = ...,
        units: tuple[OrgUnit, ...] = ...,
        plans: tuple[HiringPlan, ...] = ...,
        products: tuple[Product, ...] = ...,
        product_segments: tuple[ProductSegment, ...] = ...,
        markets: tuple[MarketSegment, ...] = ...,
        cap_entries: tuple[CapEntry, ...] = ...,
        grants: tuple[OptionGrant, ...] = ...,
        safes: tuple[Safe, ...] = ...,
        rounds: tuple[FundingRound, ...] = ...,
        term_sheets: tuple[TermSheet, ...] = ...,
        seats: tuple[BoardSeat, ...] = ...,
        pools: tuple[WorkforcePool, ...] = ...,
        rival_effects: tuple[RivalEffect, ...] = ...,
        rival_moves: tuple[RivalMove, ...] = ...,
        approaches: tuple[PoachApproach, ...] = ...,
        segment_shares: tuple[SegmentShare, ...] = ...,
        free_agents: tuple[FreeAgent, ...] = ...,
        relationships: tuple[Relationship, ...] = ...,
        events: tuple[GameEvent, ...] = ...,
        storylines: tuple[Storyline, ...] = ...,
        queued: tuple[QueuedEvent, ...] = ...,
        modifiers: tuple[Modifier, ...] = ...,
        exec_seats: tuple[ExecSeat, ...] = ...,
        authorities: tuple[Authority, ...] = ...,
        exec_decisions: tuple[ExecDecision, ...] = ...,
        proposals: tuple[Proposal, ...] = ...,
        pitches: tuple[Pitch, ...] = ...,
        pitch_policies: tuple[PitchPolicy, ...] = ...,
        area_owners: tuple[AreaOwner, ...] = ...,
        area_decisions: tuple[AreaDecision, ...] = ...,
        headcount_targets: tuple[HeadcountTarget, ...] = ...,
        macro: MacroMonth | None = ...,
        loans: tuple[Loan, ...] = ...,
        offices: tuple[Office, ...] = ...,
        regional_markets: tuple[RegionalMarket, ...] = ...,
        product_regions: tuple[ProductRegion, ...] = ...,
        marketing_splits: tuple[MarketingSplit, ...] = ...,
        regional_segments: tuple[RegionalSegment, ...] = ...,
        facilities: tuple[Facility, ...] = ...,
        supply: tuple[GoodMonth, ...] = ...,
        contracts: tuple[SupplyContract, ...] = ...,
        outages: tuple[Outage, ...] = ...,
        research_leads: tuple[ResearchLead, ...] = ...,
        research_projects: tuple[ResearchProject, ...] = ...,
        era_arrivals: tuple[EraArrival, ...] = ...,
        era_windows: tuple[EraWindow, ...] = ...,
        licenses: tuple[License, ...] = ...,
        production_contracts: tuple[ProductionContract, ...] = ...,
        production: tuple[ProductionMonth, ...] = ...,
        listings: tuple[Listing, ...] = ...,
        public_companies: tuple[PublicCompany, ...] = ...,
        guidance: tuple[Guidance, ...] = ...,
        share_months: tuple[ShareMonth, ...] = ...,
        ceos: tuple[Ceo, ...] = ...,
        ceo_decisions: tuple[CeoDecision, ...] = ...,
        rival_listings: tuple[RivalListing, ...] = ...,
        target_files: tuple[TargetFile, ...] = ...,
        deals: tuple[Deal, ...] = ...,
        acquisitions: tuple[Acquisition, ...] = ...,
        acquired_people: tuple[AcquiredPerson, ...] = ...,
        press_moments: tuple[PressMoment, ...] = ...,
        promises: tuple[Promise, ...] = ...,
        credibility: tuple[Credibility, ...] = ...,
        feuds: tuple[Feud, ...] = ...,
        statements: tuple[Statement, ...] = ...,
        departures: tuple[Departure, ...] = ...,
        scores: tuple[CompanyScore, ...] = ...,
        mode: GameMode | None = ...,
        rankings: tuple[Ranking, ...] = ...,
        quarter_marks: tuple[QuarterMark, ...] = ...,
        ventures: tuple[Venture, ...] = ...,
        founder_lives: tuple[FounderLife, ...] = ...,
        personal_book: tuple[PersonalEntry, ...] = ...,
        foundations: tuple[Foundation, ...] = ...,
        influence: tuple[Influence, ...] = ...,
        startup_rounds: tuple[StartupRound, ...] = ...,
        angel_stakes: tuple[AngelStake, ...] = ...,
        public_holdings: tuple[PublicHolding, ...] = ...,
        personal_trades: tuple[PersonalTrade, ...] = ...,
        family_offices: tuple[FamilyOffice, ...] = ...,
        wealth_points: tuple[WealthPoint, ...] = ...,
        market_index: tuple[IndexPoint, ...] = ...,
        network: tuple[NetworkEntry, ...] = ...,
        ownerships: tuple[Ownership, ...] = ...,
        holdings: tuple[Holding, ...] = ...,
        stakes: tuple[Stake, ...] = ...,
        mandates: tuple[Mandate, ...] = ...,
        group_pitches: tuple[GroupPitch, ...] = ...,
        group_listings: tuple[GroupListing, ...] = ...,
        personal_stakes: tuple[PersonalStake, ...] = ...,
        transfer_flows: tuple[TransferFlow, ...] = ...,
        commodity_deals: tuple[CommodityDeal, ...] = ...,
        geo_blocks: tuple[GeoBlock, ...] = ...,
        supplier_licences: tuple[SupplierLicence, ...] = ...,
        desk_studies: tuple[DeskStudy, ...] = ...,
        projects: tuple[Project, ...] = ...,
        holes: tuple[Hole, ...] = ...,
        refineries: tuple[Refinery, ...] = ...,
        refining_deals: tuple[RefiningDeal, ...] = ...,
        own_supply: tuple[OwnSupply, ...] = ...,
        fabs: tuple[Fab, ...] = ...,
        relations: tuple[Relation, ...] = ...,
        foundry_contracts: tuple[FoundryContract, ...] = ...,
        mines: tuple[Mine, ...] = ...,
        mine_deals: tuple[MineDeal, ...] = ...,
        rival_bids: tuple[RivalBid, ...] = ...,
        tension: tuple[TensionMonth, ...] = ...,
        seeded_rules: tuple[SeededRule, ...] = ...,
        suspensions: tuple[Suspension, ...] = ...,
        licences: tuple[Licence, ...] = ...,
        variants: tuple[Variant, ...] = ...,
        entity_listings: tuple[EntityListing, ...] = ...,
        sites: tuple[Site, ...] = ...,
        exits: tuple[Exit, ...] = ...,
        geo_notices: tuple[Notice, ...] = ...,
        chain_companies: tuple[ChainCompany, ...] = ...,
        world_facilities: tuple[WorldFacility, ...] = ...,
        world_goods: tuple[WorldGood, ...] = ...,
        region_cycles: tuple[RegionCycle, ...] = ...,
        world_news: tuple[WorldNews, ...] = ...,
        rival_deals: tuple[RivalDeal, ...] = ...,
        rival_mandates: tuple[RivalMandate, ...] = ...,
        world_offtakes: tuple[WorldOfftake, ...] = ...,
        world_bids: tuple[WorldBid, ...] = ...,
        china_lags: tuple[ChinaLag, ...] = ...,
        family: Family | None = ...,
        family_members: tuple[FamilyMember, ...] = ...,
        platforms: tuple[Platform, ...] = ...,
        platform_regions: tuple[PlatformRegion, ...] = ...,
        device_runs: tuple[DeviceRun, ...] = ...,
        platform_listings: tuple[PlatformListing, ...] = ...,
        platform_reviews: tuple[Review, ...] = ...,
        open_sources: tuple[OpenSource, ...] = ...,
        standards: tuple[Standard, ...] = ...,
        product_standards: tuple[ProductStandard, ...] = ...,
        steering_products: tuple[int, ...] = ...,
        rival_stores: tuple[RivalStore, ...] = ...,
        plants: tuple[Plant, ...] = ...,
        ppas: tuple[Ppa, ...] = ...,
        grid_queue: tuple[QueueEntry, ...] = ...,
        power_months: tuple[PowerMonth, ...] = ...,
        grid_outages: tuple[GridOutage, ...] = ...,
        region_paths: tuple[RegionPath, ...] = ...,
        power_world: PowerWorld = ...,
        designations: tuple[Designation, ...] = ...,
        designation_warnings: tuple[DesignationWarning, ...] = ...,
        duties: tuple[Duty, ...] = ...,
        reg_cases: tuple[Case, ...] = ...,
        reg_watches: tuple[Watch, ...] = ...,
        reg_orders: tuple[Order, ...] = ...,
        reg_turnover: tuple[tuple[int, tuple[int, ...]], ...] = ...,
        tool_orders: tuple[ToolOrder, ...] = ...,
        tool_deliveries: tuple[Delivery, ...] = ...,
        supplier_years: tuple[SupplierYear, ...] = ...,
        tool_stock: tuple[ToolStock, ...] = ...,
        programmes: tuple[Programme, ...] = ...,
        own_tools: tuple[OwnTools, ...] = ...,
        fab_tools: tuple[FabTools, ...] = ...,
        vehicle_specs: tuple[VehicleSpec, ...] = ...,
        cell_plants: tuple[CellPlant, ...] = ...,
        charging_networks: tuple[ChargingNetwork, ...] = ...,
        cell_lots: tuple[CellLot, ...] = ...,
        vehicle_months: tuple[VehicleMonth, ...] = ...,
        incidents: tuple[Incident, ...] = ...,
        vehicle_world: VehicleWorld = ...,
        med_designs: tuple[Design, ...] = ...,
        med_submissions: tuple[Submission, ...] = ...,
        med_clearances: tuple[Clearance, ...] = ...,
        med_studies: tuple[Study, ...] = ...,
        med_coverage: tuple[Coverage, ...] = ...,
        med_adoption: tuple[Adoption, ...] = ...,
        plant_quality: tuple[PlantQuality, ...] = ...,
        med_inspections: tuple[Inspection, ...] = ...,
        med_recalls: tuple[Recall, ...] = ...,
        med_drift: tuple[Drift, ...] = ...,
        dynasty: DynastyState | None = ...,
        plant_automations: tuple[PlantAutomation, ...] = ...,
        humanoid_specs: tuple[HumanoidSpec, ...] = ...,
        zones: tuple[Zone, ...] = ...,
        depots: tuple[Depot, ...] = ...,
        zone_months: tuple[ZoneMonth, ...] = ...,
        robo_incidents: tuple[RoboIncident, ...] = ...,
        robotics_world: RoboticsWorld = ...,
        pharma_programmes: tuple[pharma.Programme, ...] = ...,
        pharma_readouts: tuple[pharma.Readout, ...] = ...,
        pharma_reviews: tuple[pharma.Review, ...] = ...,
        pharma_authorisations: tuple[pharma.Authorisation, ...] = ...,
        pharma_drugs: tuple[pharma.Drug, ...] = ...,
        pharma_hta: tuple[pharma.Hta, ...] = ...,
        pharma_months: tuple[pharma.DrugMonth, ...] = ...,
        pharma_seeded: tuple[pharma.SeededDrug, ...] = ...,
        pharma_rules: tuple[pharma.Rule, ...] = ...,
        pharma_ira: tuple[pharma.IraPick, ...] = ...,
        pharma_plants: tuple[pharma.Plant, ...] = ...,
        pharma_supply: tuple[pharma.Supply, ...] = ...,
        pharma_inspections: tuple[pharma.Inspection, ...] = ...,
        pharma_recalls: tuple[pharma.Recall, ...] = ...,
        pharma_assets: tuple[pharma.Asset, ...] = ...,
        pharma_deals: tuple[pharma.Deal, ...] = ...,
        pharma_markets: tuple[pharma.MarketLevel, ...] = ...,
        space: SpaceState = ...,
        telecom: TelecomState = ...,
        fx: FxState = ...,
        finserv: FinservState = ...,
        media: MediaState = ...,
        careers: CareersState = ...,
        tenders: tuple[Tender, ...] = ...,
        gov_bids: tuple[Bid, ...] = ...,
        protests: tuple[Protest, ...] = ...,
        gov_contracts: tuple[Contract, ...] = ...,
        clearances: tuple[GovClearance, ...] = ...,
        facility_clearances: tuple[FacilityClearance, ...] = ...,
        controlled_products: tuple[ControlledProduct, ...] = ...,
        defence_records: tuple[DefenceRecord, ...] = ...,
        government_world: GovernmentWorld = ...,
        next_ids: NextIds = ...,
        rival_strategy: StrategyState = ...,
        talent: TalentState = ...,
        succession: SuccessionState = ...,
        scale: ScaleState = ...,
        board_room: BoardState = ...,
    ) -> None: ...
    @overload
    def __init__(
        self, *, meta: CoreMeta, turn: int, subs: Mapping[str, object], registry: SubStateRegistry
    ) -> None: ...
    def __init__(self, **fields: Any) -> None:
        """Either the recorded keyword constructor (every field by name, as before M56:
        migration 0009 and the mappers build states this way), or sim-core's CoreState form
        (meta, turn, subs, registry: what `dataclasses.replace` and CoreState's `with_*` pass),
        which shares the groups it is given."""
        if "subs" in fields:
            subs = fields["subs"]
            if not set(fields) >= _CORE_FIELDS or set(subs) != set(GROUPS):
                raise TypeError(
                    f"GameState(): a CoreState needs meta, turn and every group: {sorted(fields)}"
                )
            _assemble(self, fields["turn"], tuple(subs[key] for key in GROUPS), fields["meta"])
            changes = {k: v for k, v in fields.items() if k not in _CORE_FIELDS}
            if changes:  # `dataclasses.replace(state, field=...)`: the field goes to its group
                changed = _copy_state(self, changes)
                _assemble(self, changed.turn, _GET_GROUPS(changed), changed.meta)
            return
        unknown = set(fields) - _INIT_FIELDS
        missing = _REQUIRED - set(fields)
        if unknown or missing:
            raise TypeError(f"GameState(): unknown {sorted(unknown)}, missing {sorted(missing)}")
        groups = tuple(
            kind(**{name: fields[name] for name in names if name in fields})
            for kind, names in zip(GROUP_TYPES, GROUP_FIELDS, strict=True)
        )
        _assemble(self, fields["turn"], groups)

    def evolve(self, **changes: Unpack[StateChanges]) -> GameState:
        """A new state with `changes` (M56: what `dataclasses.replace` did before GameState
        became a CoreState); each change goes to its group, the others are shared."""
        return _copy_state(self, dict(changes))

    def __reduce__(self) -> tuple[object, ...]:
        """Pickled as its turn, groups and meta (the balance runs send states to worker
        processes; `subs` is a read-only mapping, rebuilt from the groups)."""
        return (_rebuild_state, (self.turn, _GET_GROUPS(self), self.meta))

    @property
    def save_meta(self) -> SaveMeta:
        return self._g_save.save_meta

    @property
    def companies(self) -> tuple[CompanyState, ...]:
        return self._g_companies.companies

    @property
    def people(self) -> tuple[Person, ...]:
        return self._g_people.people

    @property
    def employments(self) -> tuple[Employment, ...]:
        return self._g_people.employments

    @property
    def reveals(self) -> tuple[RevealState, ...]:
        return self._g_people.reveals

    @property
    def searches(self) -> tuple[Search, ...]:
        return self._g_people.searches

    @property
    def candidates(self) -> tuple[Candidate, ...]:
        return self._g_people.candidates

    @property
    def offers(self) -> tuple[Offer, ...]:
        return self._g_people.offers

    @property
    def person_states(self) -> tuple[PersonState, ...]:
        return self._g_people.person_states

    @property
    def units(self) -> tuple[OrgUnit, ...]:
        return self._g_org.units

    @property
    def plans(self) -> tuple[HiringPlan, ...]:
        return self._g_org.plans

    @property
    def products(self) -> tuple[Product, ...]:
        return self._g_products.products

    @property
    def product_segments(self) -> tuple[ProductSegment, ...]:
        return self._g_products.product_segments

    @property
    def markets(self) -> tuple[MarketSegment, ...]:
        return self._g_products.markets

    @property
    def cap_entries(self) -> tuple[CapEntry, ...]:
        return self._g_finance.cap_entries

    @property
    def grants(self) -> tuple[OptionGrant, ...]:
        return self._g_finance.grants

    @property
    def safes(self) -> tuple[Safe, ...]:
        return self._g_finance.safes

    @property
    def rounds(self) -> tuple[FundingRound, ...]:
        return self._g_finance.rounds

    @property
    def term_sheets(self) -> tuple[TermSheet, ...]:
        return self._g_finance.term_sheets

    @property
    def seats(self) -> tuple[BoardSeat, ...]:
        return self._g_finance.seats

    @property
    def pools(self) -> tuple[WorkforcePool, ...]:
        return self._g_rivals.pools

    @property
    def rival_effects(self) -> tuple[RivalEffect, ...]:
        return self._g_rivals.rival_effects

    @property
    def rival_moves(self) -> tuple[RivalMove, ...]:
        return self._g_rivals.rival_moves

    @property
    def approaches(self) -> tuple[PoachApproach, ...]:
        return self._g_rivals.approaches

    @property
    def segment_shares(self) -> tuple[SegmentShare, ...]:
        return self._g_rivals.segment_shares

    @property
    def free_agents(self) -> tuple[FreeAgent, ...]:
        return self._g_rivals.free_agents

    @property
    def relationships(self) -> tuple[Relationship, ...]:
        return self._g_events.relationships

    @property
    def events(self) -> tuple[GameEvent, ...]:
        return self._g_events.events

    @property
    def storylines(self) -> tuple[Storyline, ...]:
        return self._g_events.storylines

    @property
    def queued(self) -> tuple[QueuedEvent, ...]:
        return self._g_events.queued

    @property
    def modifiers(self) -> tuple[Modifier, ...]:
        return self._g_events.modifiers

    @property
    def exec_seats(self) -> tuple[ExecSeat, ...]:
        return self._g_executives.exec_seats

    @property
    def authorities(self) -> tuple[Authority, ...]:
        return self._g_executives.authorities

    @property
    def exec_decisions(self) -> tuple[ExecDecision, ...]:
        return self._g_executives.exec_decisions

    @property
    def proposals(self) -> tuple[Proposal, ...]:
        return self._g_executives.proposals

    @property
    def pitches(self) -> tuple[Pitch, ...]:
        return self._g_executives.pitches

    @property
    def pitch_policies(self) -> tuple[PitchPolicy, ...]:
        return self._g_executives.pitch_policies

    @property
    def area_owners(self) -> tuple[AreaOwner, ...]:
        return self._g_automation.area_owners

    @property
    def area_decisions(self) -> tuple[AreaDecision, ...]:
        return self._g_automation.area_decisions

    @property
    def headcount_targets(self) -> tuple[HeadcountTarget, ...]:
        return self._g_automation.headcount_targets

    @property
    def macro(self) -> MacroMonth | None:
        return self._g_macro.macro

    @property
    def loans(self) -> tuple[Loan, ...]:
        return self._g_macro.loans

    @property
    def offices(self) -> tuple[Office, ...]:
        return self._g_regions.offices

    @property
    def regional_markets(self) -> tuple[RegionalMarket, ...]:
        return self._g_regions.regional_markets

    @property
    def product_regions(self) -> tuple[ProductRegion, ...]:
        return self._g_regions.product_regions

    @property
    def marketing_splits(self) -> tuple[MarketingSplit, ...]:
        return self._g_regions.marketing_splits

    @property
    def regional_segments(self) -> tuple[RegionalSegment, ...]:
        return self._g_regions.regional_segments

    @property
    def facilities(self) -> tuple[Facility, ...]:
        return self._g_facilities.facilities

    @property
    def supply(self) -> tuple[GoodMonth, ...]:
        return self._g_facilities.supply

    @property
    def contracts(self) -> tuple[SupplyContract, ...]:
        return self._g_facilities.contracts

    @property
    def outages(self) -> tuple[Outage, ...]:
        return self._g_facilities.outages

    @property
    def research_leads(self) -> tuple[ResearchLead, ...]:
        return self._g_research.research_leads

    @property
    def research_projects(self) -> tuple[ResearchProject, ...]:
        return self._g_research.research_projects

    @property
    def era_arrivals(self) -> tuple[EraArrival, ...]:
        return self._g_research.era_arrivals

    @property
    def era_windows(self) -> tuple[EraWindow, ...]:
        return self._g_research.era_windows

    @property
    def licenses(self) -> tuple[License, ...]:
        return self._g_research.licenses

    @property
    def production_contracts(self) -> tuple[ProductionContract, ...]:
        return self._g_production.production_contracts

    @property
    def production(self) -> tuple[ProductionMonth, ...]:
        return self._g_production.production

    @property
    def listings(self) -> tuple[Listing, ...]:
        return self._g_public.listings

    @property
    def public_companies(self) -> tuple[PublicCompany, ...]:
        return self._g_public.public_companies

    @property
    def guidance(self) -> tuple[Guidance, ...]:
        return self._g_public.guidance

    @property
    def share_months(self) -> tuple[ShareMonth, ...]:
        return self._g_public.share_months

    @property
    def ceos(self) -> tuple[Ceo, ...]:
        return self._g_public.ceos

    @property
    def ceo_decisions(self) -> tuple[CeoDecision, ...]:
        return self._g_public.ceo_decisions

    @property
    def rival_listings(self) -> tuple[RivalListing, ...]:
        return self._g_mna.rival_listings

    @property
    def target_files(self) -> tuple[TargetFile, ...]:
        return self._g_mna.target_files

    @property
    def deals(self) -> tuple[Deal, ...]:
        return self._g_mna.deals

    @property
    def acquisitions(self) -> tuple[Acquisition, ...]:
        return self._g_mna.acquisitions

    @property
    def acquired_people(self) -> tuple[AcquiredPerson, ...]:
        return self._g_mna.acquired_people

    @property
    def press_moments(self) -> tuple[PressMoment, ...]:
        return self._g_press.press_moments

    @property
    def promises(self) -> tuple[Promise, ...]:
        return self._g_press.promises

    @property
    def credibility(self) -> tuple[Credibility, ...]:
        return self._g_press.credibility

    @property
    def feuds(self) -> tuple[Feud, ...]:
        return self._g_press.feuds

    @property
    def statements(self) -> tuple[Statement, ...]:
        return self._g_press.statements

    @property
    def departures(self) -> tuple[Departure, ...]:
        return self._g_press.departures

    @property
    def scores(self) -> tuple[CompanyScore, ...]:
        return self._g_modes.scores

    @property
    def mode(self) -> GameMode | None:
        return self._g_modes.mode

    @property
    def rankings(self) -> tuple[Ranking, ...]:
        return self._g_modes.rankings

    @property
    def quarter_marks(self) -> tuple[QuarterMark, ...]:
        return self._g_modes.quarter_marks

    @property
    def ventures(self) -> tuple[Venture, ...]:
        return self._g_modes.ventures

    @property
    def founder_lives(self) -> tuple[FounderLife, ...]:
        return self._g_founder.founder_lives

    @property
    def personal_book(self) -> tuple[PersonalEntry, ...]:
        return self._g_founder.personal_book

    @property
    def foundations(self) -> tuple[Foundation, ...]:
        return self._g_founder.foundations

    @property
    def influence(self) -> tuple[Influence, ...]:
        return self._g_founder.influence

    @property
    def startup_rounds(self) -> tuple[StartupRound, ...]:
        return self._g_investing.startup_rounds

    @property
    def angel_stakes(self) -> tuple[AngelStake, ...]:
        return self._g_investing.angel_stakes

    @property
    def public_holdings(self) -> tuple[PublicHolding, ...]:
        return self._g_investing.public_holdings

    @property
    def personal_trades(self) -> tuple[PersonalTrade, ...]:
        return self._g_investing.personal_trades

    @property
    def family_offices(self) -> tuple[FamilyOffice, ...]:
        return self._g_investing.family_offices

    @property
    def wealth_points(self) -> tuple[WealthPoint, ...]:
        return self._g_investing.wealth_points

    @property
    def market_index(self) -> tuple[IndexPoint, ...]:
        return self._g_investing.market_index

    @property
    def network(self) -> tuple[NetworkEntry, ...]:
        return self._g_investing.network

    @property
    def ownerships(self) -> tuple[Ownership, ...]:
        return self._g_group.ownerships

    @property
    def holdings(self) -> tuple[Holding, ...]:
        return self._g_group.holdings

    @property
    def stakes(self) -> tuple[Stake, ...]:
        return self._g_group.stakes

    @property
    def mandates(self) -> tuple[Mandate, ...]:
        return self._g_group.mandates

    @property
    def group_pitches(self) -> tuple[GroupPitch, ...]:
        return self._g_group.group_pitches

    @property
    def group_listings(self) -> tuple[GroupListing, ...]:
        return self._g_group.group_listings

    @property
    def personal_stakes(self) -> tuple[PersonalStake, ...]:
        return self._g_group.personal_stakes

    @property
    def transfer_flows(self) -> tuple[TransferFlow, ...]:
        return self._g_group.transfer_flows

    @property
    def commodity_deals(self) -> tuple[CommodityDeal, ...]:
        return self._g_group.commodity_deals

    @property
    def geo_blocks(self) -> tuple[GeoBlock, ...]:
        return self._g_exploration.geo_blocks

    @property
    def supplier_licences(self) -> tuple[SupplierLicence, ...]:
        return self._g_exploration.supplier_licences

    @property
    def desk_studies(self) -> tuple[DeskStudy, ...]:
        return self._g_exploration.desk_studies

    @property
    def projects(self) -> tuple[Project, ...]:
        return self._g_exploration.projects

    @property
    def holes(self) -> tuple[Hole, ...]:
        return self._g_exploration.holes

    @property
    def refineries(self) -> tuple[Refinery, ...]:
        return self._g_refining.refineries

    @property
    def refining_deals(self) -> tuple[RefiningDeal, ...]:
        return self._g_refining.refining_deals

    @property
    def own_supply(self) -> tuple[OwnSupply, ...]:
        return self._g_refining.own_supply

    @property
    def fabs(self) -> tuple[Fab, ...]:
        return self._g_fabs.fabs

    @property
    def relations(self) -> tuple[Relation, ...]:
        return self._g_fabs.relations

    @property
    def foundry_contracts(self) -> tuple[FoundryContract, ...]:
        return self._g_fabs.foundry_contracts

    @property
    def mines(self) -> tuple[Mine, ...]:
        return self._g_mining.mines

    @property
    def mine_deals(self) -> tuple[MineDeal, ...]:
        return self._g_mining.mine_deals

    @property
    def rival_bids(self) -> tuple[RivalBid, ...]:
        return self._g_mining.rival_bids

    @property
    def tension(self) -> tuple[TensionMonth, ...]:
        return self._g_geopolitics.tension

    @property
    def seeded_rules(self) -> tuple[SeededRule, ...]:
        return self._g_geopolitics.seeded_rules

    @property
    def suspensions(self) -> tuple[Suspension, ...]:
        return self._g_geopolitics.suspensions

    @property
    def licences(self) -> tuple[Licence, ...]:
        return self._g_geopolitics.licences

    @property
    def variants(self) -> tuple[Variant, ...]:
        return self._g_geopolitics.variants

    @property
    def entity_listings(self) -> tuple[EntityListing, ...]:
        return self._g_geopolitics.entity_listings

    @property
    def sites(self) -> tuple[Site, ...]:
        return self._g_geopolitics.sites

    @property
    def exits(self) -> tuple[Exit, ...]:
        return self._g_geopolitics.exits

    @property
    def geo_notices(self) -> tuple[Notice, ...]:
        return self._g_geopolitics.geo_notices

    @property
    def chain_companies(self) -> tuple[ChainCompany, ...]:
        return self._g_world.chain_companies

    @property
    def world_facilities(self) -> tuple[WorldFacility, ...]:
        return self._g_world.world_facilities

    @property
    def world_goods(self) -> tuple[WorldGood, ...]:
        return self._g_world.world_goods

    @property
    def region_cycles(self) -> tuple[RegionCycle, ...]:
        return self._g_world.region_cycles

    @property
    def world_news(self) -> tuple[WorldNews, ...]:
        return self._g_world.world_news

    @property
    def rival_deals(self) -> tuple[RivalDeal, ...]:
        return self._g_world.rival_deals

    @property
    def rival_mandates(self) -> tuple[RivalMandate, ...]:
        return self._g_world.rival_mandates

    @property
    def world_offtakes(self) -> tuple[WorldOfftake, ...]:
        return self._g_world.world_offtakes

    @property
    def world_bids(self) -> tuple[WorldBid, ...]:
        return self._g_world.world_bids

    @property
    def china_lags(self) -> tuple[ChinaLag, ...]:
        return self._g_world.china_lags

    @property
    def family(self) -> Family | None:
        return self._g_family.family

    @property
    def family_members(self) -> tuple[FamilyMember, ...]:
        return self._g_family.family_members

    @property
    def platforms(self) -> tuple[Platform, ...]:
        return self._g_platforms.platforms

    @property
    def platform_regions(self) -> tuple[PlatformRegion, ...]:
        return self._g_platforms.platform_regions

    @property
    def device_runs(self) -> tuple[DeviceRun, ...]:
        return self._g_platforms.device_runs

    @property
    def platform_listings(self) -> tuple[PlatformListing, ...]:
        return self._g_platforms.platform_listings

    @property
    def platform_reviews(self) -> tuple[Review, ...]:
        return self._g_platforms.platform_reviews

    @property
    def open_sources(self) -> tuple[OpenSource, ...]:
        return self._g_platforms.open_sources

    @property
    def standards(self) -> tuple[Standard, ...]:
        return self._g_platforms.standards

    @property
    def product_standards(self) -> tuple[ProductStandard, ...]:
        return self._g_platforms.product_standards

    @property
    def steering_products(self) -> tuple[int, ...]:
        return self._g_platforms.steering_products

    @property
    def rival_stores(self) -> tuple[RivalStore, ...]:
        return self._g_platforms.rival_stores

    @property
    def plants(self) -> tuple[Plant, ...]:
        return self._g_power.plants

    @property
    def ppas(self) -> tuple[Ppa, ...]:
        return self._g_power.ppas

    @property
    def grid_queue(self) -> tuple[QueueEntry, ...]:
        return self._g_power.grid_queue

    @property
    def power_months(self) -> tuple[PowerMonth, ...]:
        return self._g_power.power_months

    @property
    def grid_outages(self) -> tuple[GridOutage, ...]:
        return self._g_power.grid_outages

    @property
    def region_paths(self) -> tuple[RegionPath, ...]:
        return self._g_power.region_paths

    @property
    def power_world(self) -> PowerWorld:
        return self._g_power.power_world

    @property
    def designations(self) -> tuple[Designation, ...]:
        return self._g_regulation.designations

    @property
    def designation_warnings(self) -> tuple[DesignationWarning, ...]:
        return self._g_regulation.designation_warnings

    @property
    def duties(self) -> tuple[Duty, ...]:
        return self._g_regulation.duties

    @property
    def reg_cases(self) -> tuple[Case, ...]:
        return self._g_regulation.reg_cases

    @property
    def reg_watches(self) -> tuple[Watch, ...]:
        return self._g_regulation.reg_watches

    @property
    def reg_orders(self) -> tuple[Order, ...]:
        return self._g_regulation.reg_orders

    @property
    def reg_turnover(self) -> tuple[tuple[int, tuple[int, ...]], ...]:
        return self._g_regulation.reg_turnover

    @property
    def tool_orders(self) -> tuple[ToolOrder, ...]:
        return self._g_equipment.tool_orders

    @property
    def tool_deliveries(self) -> tuple[Delivery, ...]:
        return self._g_equipment.tool_deliveries

    @property
    def supplier_years(self) -> tuple[SupplierYear, ...]:
        return self._g_equipment.supplier_years

    @property
    def tool_stock(self) -> tuple[ToolStock, ...]:
        return self._g_equipment.tool_stock

    @property
    def programmes(self) -> tuple[Programme, ...]:
        return self._g_equipment.programmes

    @property
    def own_tools(self) -> tuple[OwnTools, ...]:
        return self._g_equipment.own_tools

    @property
    def fab_tools(self) -> tuple[FabTools, ...]:
        return self._g_equipment.fab_tools

    @property
    def vehicle_specs(self) -> tuple[VehicleSpec, ...]:
        return self._g_vehicles.vehicle_specs

    @property
    def cell_plants(self) -> tuple[CellPlant, ...]:
        return self._g_vehicles.cell_plants

    @property
    def charging_networks(self) -> tuple[ChargingNetwork, ...]:
        return self._g_vehicles.charging_networks

    @property
    def cell_lots(self) -> tuple[CellLot, ...]:
        return self._g_vehicles.cell_lots

    @property
    def vehicle_months(self) -> tuple[VehicleMonth, ...]:
        return self._g_vehicles.vehicle_months

    @property
    def incidents(self) -> tuple[Incident, ...]:
        return self._g_vehicles.incidents

    @property
    def vehicle_world(self) -> VehicleWorld:
        return self._g_vehicles.vehicle_world

    @property
    def med_designs(self) -> tuple[Design, ...]:
        return self._g_medical.med_designs

    @property
    def med_submissions(self) -> tuple[Submission, ...]:
        return self._g_medical.med_submissions

    @property
    def med_clearances(self) -> tuple[Clearance, ...]:
        return self._g_medical.med_clearances

    @property
    def med_studies(self) -> tuple[Study, ...]:
        return self._g_medical.med_studies

    @property
    def med_coverage(self) -> tuple[Coverage, ...]:
        return self._g_medical.med_coverage

    @property
    def med_adoption(self) -> tuple[Adoption, ...]:
        return self._g_medical.med_adoption

    @property
    def plant_quality(self) -> tuple[PlantQuality, ...]:
        return self._g_medical.plant_quality

    @property
    def med_inspections(self) -> tuple[Inspection, ...]:
        return self._g_medical.med_inspections

    @property
    def med_recalls(self) -> tuple[Recall, ...]:
        return self._g_medical.med_recalls

    @property
    def med_drift(self) -> tuple[Drift, ...]:
        return self._g_medical.med_drift

    @property
    def dynasty(self) -> DynastyState | None:
        return self._g_dynasty.dynasty

    @property
    def plant_automations(self) -> tuple[PlantAutomation, ...]:
        return self._g_robotics.plant_automations

    @property
    def humanoid_specs(self) -> tuple[HumanoidSpec, ...]:
        return self._g_robotics.humanoid_specs

    @property
    def zones(self) -> tuple[Zone, ...]:
        return self._g_robotics.zones

    @property
    def depots(self) -> tuple[Depot, ...]:
        return self._g_robotics.depots

    @property
    def zone_months(self) -> tuple[ZoneMonth, ...]:
        return self._g_robotics.zone_months

    @property
    def robo_incidents(self) -> tuple[RoboIncident, ...]:
        return self._g_robotics.robo_incidents

    @property
    def robotics_world(self) -> RoboticsWorld:
        return self._g_robotics.robotics_world

    @property
    def pharma_programmes(self) -> tuple[pharma.Programme, ...]:
        return self._g_pharma.pharma_programmes

    @property
    def pharma_readouts(self) -> tuple[pharma.Readout, ...]:
        return self._g_pharma.pharma_readouts

    @property
    def pharma_reviews(self) -> tuple[pharma.Review, ...]:
        return self._g_pharma.pharma_reviews

    @property
    def pharma_authorisations(self) -> tuple[pharma.Authorisation, ...]:
        return self._g_pharma.pharma_authorisations

    @property
    def pharma_drugs(self) -> tuple[pharma.Drug, ...]:
        return self._g_pharma.pharma_drugs

    @property
    def pharma_hta(self) -> tuple[pharma.Hta, ...]:
        return self._g_pharma.pharma_hta

    @property
    def pharma_months(self) -> tuple[pharma.DrugMonth, ...]:
        return self._g_pharma.pharma_months

    @property
    def pharma_seeded(self) -> tuple[pharma.SeededDrug, ...]:
        return self._g_pharma.pharma_seeded

    @property
    def pharma_rules(self) -> tuple[pharma.Rule, ...]:
        return self._g_pharma.pharma_rules

    @property
    def pharma_ira(self) -> tuple[pharma.IraPick, ...]:
        return self._g_pharma.pharma_ira

    @property
    def pharma_plants(self) -> tuple[pharma.Plant, ...]:
        return self._g_pharma.pharma_plants

    @property
    def pharma_supply(self) -> tuple[pharma.Supply, ...]:
        return self._g_pharma.pharma_supply

    @property
    def pharma_inspections(self) -> tuple[pharma.Inspection, ...]:
        return self._g_pharma.pharma_inspections

    @property
    def pharma_recalls(self) -> tuple[pharma.Recall, ...]:
        return self._g_pharma.pharma_recalls

    @property
    def pharma_assets(self) -> tuple[pharma.Asset, ...]:
        return self._g_pharma.pharma_assets

    @property
    def pharma_deals(self) -> tuple[pharma.Deal, ...]:
        return self._g_pharma.pharma_deals

    @property
    def pharma_markets(self) -> tuple[pharma.MarketLevel, ...]:
        return self._g_pharma.pharma_markets

    @property
    def space(self) -> SpaceState:
        return self._g_space.space

    @property
    def telecom(self) -> TelecomState:
        return self._g_telecom.telecom

    @property
    def fx(self) -> FxState:
        return self._g_fx.fx

    @property
    def finserv(self) -> FinservState:
        return self._g_finserv.finserv

    @property
    def media(self) -> MediaState:
        return self._g_media.media

    @property
    def careers(self) -> CareersState:
        return self._g_careers.careers

    @property
    def rival_strategy(self) -> StrategyState:
        return self._g_strategy.rival_strategy

    @property
    def talent(self) -> TalentState:
        return self._g_talent.talent

    @property
    def succession(self) -> SuccessionState:
        return self._g_succession.succession

    @property
    def scale(self) -> ScaleState:
        return self._g_scale.scale

    @property
    def board_room(self) -> BoardState:
        return self._g_board_room.board_room

    @property
    def tenders(self) -> tuple[Tender, ...]:
        return self._g_government.tenders

    @property
    def gov_bids(self) -> tuple[Bid, ...]:
        return self._g_government.gov_bids

    @property
    def protests(self) -> tuple[Protest, ...]:
        return self._g_government.protests

    @property
    def gov_contracts(self) -> tuple[Contract, ...]:
        return self._g_government.gov_contracts

    @property
    def clearances(self) -> tuple[GovClearance, ...]:
        return self._g_government.clearances

    @property
    def facility_clearances(self) -> tuple[FacilityClearance, ...]:
        return self._g_government.facility_clearances

    @property
    def controlled_products(self) -> tuple[ControlledProduct, ...]:
        return self._g_government.controlled_products

    @property
    def defence_records(self) -> tuple[DefenceRecord, ...]:
        return self._g_government.defence_records

    @property
    def government_world(self) -> GovernmentWorld:
        return self._g_government.government_world

    @property
    def next_ids(self) -> NextIds:
        return self._g_ids.next_ids

    def vehicle_spec(self, product_id: int) -> VehicleSpec | None:  # M38 (49.1)
        return next((v for v in self.vehicle_specs if v.product_id == product_id), None)

    def tender(self, tender_id: int) -> Tender | None:  # M44 (57.1)
        return next((t for t in self.tenders if t.id == tender_id), None)

    def defence_record(self, company_id: int) -> DefenceRecord | None:  # M44 (57.4)
        return next((r for r in self.defence_records if r.company_id == company_id), None)

    def plant_automation(self, facility_id: int) -> PlantAutomation | None:  # M39 (53.1)
        return next((a for a in self.plant_automations if a.facility_id == facility_id), None)

    def zone(self, zone_id: int) -> Zone | None:  # M39 (53.3)
        return next((z for z in self.zones if z.id == zone_id), None)

    def humanoid_spec(self, product_id: int) -> HumanoidSpec | None:  # M39 (53.2)
        return next((h for h in self.humanoid_specs if h.product_id == product_id), None)

    def cell_plant(self, facility_id: int) -> CellPlant | None:  # M38 (49.2)
        return next((c for c in self.cell_plants if c.facility_id == facility_id), None)

    def platform(self, platform_id: int) -> Platform | None:  # M31 (44.1)
        return next((p for p in self.platforms if p.id == platform_id), None)

    def platform_region(self, platform_id: int, region: str) -> PlatformRegion | None:
        return next(
            (
                r
                for r in self.platform_regions
                if r.platform_id == platform_id and r.region == region
            ),
            None,
        )

    def device_run(self, product_id: int) -> DeviceRun | None:
        return next((d for d in self.device_runs if d.product_id == product_id), None)

    def mine(self, mine_id: int) -> Mine | None:
        return next((m for m in self.mines if m.id == mine_id), None)

    def company(self, company_id: int) -> CompanyState:
        by_id: dict[int, CompanyState] = derived(
            self, "companies_by_id", lambda: _first_by_id(self.companies)
        )
        try:
            return by_id[company_id]
        except KeyError:
            raise KeyError(company_id) from None

    def person(self, person_id: int) -> Person:
        """By binary search: `people` is kept sorted by id (`with_person`); the scan after a
        miss only matters for a hand-built, unsorted tuple."""
        people = self.people
        i = bisect_left(people, person_id, key=_ID)
        if i < len(people) and people[i].id == person_id:
            return people[i]
        for person in people:
            if person.id == person_id:
                return person
        raise KeyError(person_id)

    def staff(self, company_id: int) -> tuple[Employment, ...]:
        """Active and notice employments of a company, by employment id."""
        by_company: dict[int, tuple[Employment, ...]] = from_inputs(
            self.employments, "staff_by_company", lambda: _staff_by_company(self.employments)
        )
        return by_company.get(company_id, ())

    def reveal(self, observer_company_id: int, person_id: int) -> RevealState | None:
        """By binary search (M30): `reveals` is kept sorted by (observer, person) with one
        record a pair (`with_reveal`, the mappers' load, filters that keep order)."""
        reveals = self.reveals
        key = (observer_company_id, person_id)
        i = bisect_left(reveals, key, key=_REVEAL_KEY)
        found = reveals[i] if i < len(reveals) and _REVEAL_KEY(reveals[i]) == key else None
        if MEMO_CHECK:
            scan = next((r for r in reveals if _REVEAL_KEY(r) == key), None)
            if scan is not found:
                raise AssertionError(f"reveals are not sorted by (observer, person): {key}")
        return found

    def employment_of(self, person_id: int) -> Employment | None:
        """The person's active or notice employment, if any."""
        by_person: dict[int, Employment] = from_inputs(
            self.employments, "staff_by_person", lambda: _staff_by_person(self.employments)
        )
        return by_person.get(person_id)

    def founder_of(self, company_id: int) -> Person | None:
        """Kept with the holdings, employments and people it reads (M45: morale, persona and
        foundation effects asked it of every employee's company, scanning the staff)."""
        return from_all(
            (self.holdings, self.employments, self.people),
            ("founder_of", company_id),
            lambda: self._founder_of(company_id),
        )

    def _founder_of(self, company_id: int) -> Person | None:
        for h in self.holdings:  # M16 (31.2): a holding company's founder is its Chair
            if h.company_id == company_id:
                return self.person(h.chair_id)
        # (no holdings: the loop is empty, so games without one read staff as before)
        for e in self.staff(company_id):
            person = self.person(e.person_id)
            if person.is_founder:
                return person
        return None

    def person_state(self, person_id: int) -> PersonState:
        by_person: dict[int, PersonState] = from_inputs(
            self.person_states, "by_person", lambda: _first_by(self.person_states, _PERSON_ID)
        )
        found = by_person.get(person_id)
        return found if found is not None else PersonState(person_id=person_id)

    def candidate(self, person_id: int) -> Candidate | None:
        for c in self.candidates:
            if c.person_id == person_id:
                return c
        return None

    def open_candidates(self, company_id: int) -> tuple[Candidate, ...]:
        return tuple(
            c for c in self.candidates if c.company_id == company_id and c.status == "open"
        )

    def search(self, search_id: int) -> Search | None:
        for s in self.searches:
            if s.id == search_id:
                return s
        return None

    def open_searches(self, company_id: int) -> tuple[Search, ...]:
        return tuple(s for s in self.searches if s.company_id == company_id and s.status == "open")

    def offer(self, offer_id: int) -> Offer | None:
        for o in self.offers:
            if o.id == offer_id:
                return o
        return None

    def pending_offers(self, company_id: int) -> tuple[Offer, ...]:
        return tuple(o for o in self.offers if o.company_id == company_id and o.status == "pending")

    def pending_offers_all(self) -> tuple[Offer, ...]:
        return tuple(o for o in self.offers if o.status == "pending")

    def pending_offer_for(self, candidate_id: int) -> Offer | None:
        for o in self.offers:
            if o.candidate_id == candidate_id and o.status == "pending":
                return o
        return None

    def unit(self, unit_id: int) -> OrgUnit | None:
        for u in self.units:
            if u.id == unit_id:
                return u
        return None

    def active_units(self, company_id: int) -> tuple[OrgUnit, ...]:
        return tuple(u for u in self.units if u.company_id == company_id and u.status == "active")

    def plan(self, plan_id: int) -> HiringPlan | None:
        for p in self.plans:
            if p.id == plan_id:
                return p
        return None

    def live_plans(self, company_id: int) -> tuple[HiringPlan, ...]:
        return tuple(p for p in self.plans if p.company_id == company_id and p.status != "closed")

    # M45: these lookups read indexes built once per tuple (`from_inputs`), in the tuple's
    # order, so they answer what a scan did: the first match, or the matches in order.

    def product(self, product_id: int) -> Product | None:
        products = self.products
        by_id: dict[int, Product] = from_inputs(
            products, "product_by_id", lambda: _first_by(products, _ID)
        )
        return by_id.get(product_id)

    def company_products(self, company_id: int) -> tuple[Product, ...]:
        products = self.products
        grouped: dict[int, tuple[Product, ...]] = from_inputs(
            products, "products_by_company", lambda: _grouped(products, _COMPANY_ID)
        )
        return grouped.get(company_id, ())

    def segments_of(self, product_id: int) -> tuple[ProductSegment, ...]:
        segments = self.product_segments
        grouped: dict[int, tuple[ProductSegment, ...]] = from_inputs(
            segments, "segments_by_product", lambda: _grouped(segments, _PRODUCT_ID)
        )
        return grouped.get(product_id, ())

    def product_segment(self, product_id: int, segment: str) -> ProductSegment | None:
        segments = self.product_segments
        by_key: dict[tuple[int, str], ProductSegment] = from_inputs(
            segments, "segment_by_key", lambda: _first_by(segments, _PRODUCT_SEGMENT)
        )
        return by_key.get((product_id, segment))

    def market(self, category: str, segment: str) -> MarketSegment | None:
        markets = self.markets
        by_key: dict[tuple[str, str], MarketSegment] = from_inputs(
            markets, "market_by_key", lambda: _first_by(markets, _MARKET_KEY)
        )
        return by_key.get((category, segment))

    # --- Finance (M4) ----------------------------------------------------------------------

    @property
    def ended(self) -> bool:
        """The game is over (ADR-0018 section 4)."""
        return self.save_meta.game_state != "active"

    def company_cap(self, company_id: int) -> tuple[CapEntry, ...]:
        return tuple(e for e in self.cap_entries if e.company_id == company_id)

    def company_grants(self, company_id: int) -> tuple[OptionGrant, ...]:
        return tuple(g for g in self.grants if g.company_id == company_id)

    def grant_for(self, employment_id: int) -> OptionGrant | None:
        for g in self.grants:
            if g.employment_id == employment_id:
                return g
        return None

    def company_safes(self, company_id: int) -> tuple[Safe, ...]:
        return tuple(s for s in self.safes if s.company_id == company_id)

    def safe(self, safe_id: int) -> Safe | None:
        for s in self.safes:
            if s.id == safe_id:
                return s
        return None

    def company_rounds(self, company_id: int) -> tuple[FundingRound, ...]:
        return tuple(r for r in self.rounds if r.company_id == company_id)

    def funding_round(self, round_id: int) -> FundingRound | None:
        for r in self.rounds:
            if r.id == round_id:
                return r
        return None

    def sheets_of(self, round_id: int) -> tuple[TermSheet, ...]:
        return tuple(t for t in self.term_sheets if t.round_id == round_id)

    def term_sheet(self, sheet_id: int) -> TermSheet | None:
        for t in self.term_sheets:
            if t.id == sheet_id:
                return t
        return None

    def company_loans(self, company_id: int) -> tuple[Loan, ...]:
        return tuple(x for x in self.loans if x.company_id == company_id)

    def loan(self, loan_id: int) -> Loan | None:
        return next((x for x in self.loans if x.id == loan_id), None)

    def board(self, company_id: int) -> tuple[BoardSeat, ...]:
        return tuple(s for s in self.seats if s.company_id == company_id)

    def ledger_companies(self) -> tuple[CompanyState, ...]:
        """Companies with books: the player and every rival still in business (M5, 15.1).
        Chain companies keep books too, but the world phase runs them (M28, 41.1)."""
        return tuple(
            c for c in self.companies if c.is_player or (c.failed_turn is None and not c.is_chain)
        )

    def company_pools(self, company_id: int) -> tuple[WorkforcePool, ...]:
        return tuple(p for p in self.pools if p.company_id == company_id)

    def rivals(self) -> tuple[CompanyState, ...]:
        """Rival companies still in business (M5); chain companies are the world's (M28)."""
        return tuple(
            c
            for c in self.companies
            if not c.is_player and c.failed_turn is None and not c.is_chain
        )

    def chain(self) -> tuple[CompanyState, ...]:
        """Chain companies still in business (M28, 41.1)."""
        return tuple(c for c in self.companies if c.is_chain and c.failed_turn is None)

    def event(self, event_id: int) -> GameEvent | None:
        return next((e for e in self.events if e.id == event_id), None)

    def authority(self, company_id: int, seat: str) -> Authority | None:
        """A seat's authority record (M10c, 24.1); None if never given."""
        return next(
            (a for a in self.authorities if a.company_id == company_id and a.seat == seat), None
        )

    def pending_pitches(self, company_id: int) -> tuple[Pitch, ...]:
        """Pitches waiting for the founder's answer (27.1, M13b)."""
        return tuple(
            p for p in self.pitches if p.company_id == company_id and p.status == "pending"
        )

    def pitch(self, pitch_id: int) -> Pitch | None:
        return next((p for p in self.pitches if p.id == pitch_id), None)

    def pitch_policy(self, company_id: int) -> PitchPolicy:
        return next(
            (p for p in self.pitch_policies if p.company_id == company_id),
            PitchPolicy(company_id),
        )

    def area_owner(self, company_id: int, area: str) -> AreaOwner | None:
        return next(
            (o for o in self.area_owners if o.company_id == company_id and o.area == area), None
        )

    def owners_of(self, company_id: int) -> tuple[AreaOwner, ...]:
        return tuple(o for o in self.area_owners if o.company_id == company_id)

    def pending_proposals(self, company_id: int) -> tuple[Proposal, ...]:
        return tuple(
            p for p in self.proposals if p.company_id == company_id and p.status == "pending"
        )

    def open_events(self, company_id: int) -> tuple[GameEvent, ...]:
        """Events shown this month or earlier that are not answered yet."""
        return tuple(
            e
            for e in self.events
            if e.company_id == company_id and e.is_open and e.turn <= self.turn
        )

    def storyline(self, storyline_id: int) -> Storyline | None:
        return next((s for s in self.storylines if s.id == storyline_id), None)

    def relationship_map(self) -> Mapping[tuple[int, int], Relationship]:
        """The pairs by key, built once per relationships tuple (read-only; M14 turn time:
        morale, events and the phase all ask, and a 200-person unit has 18,000 pairs)."""
        rels = self.relationships
        hit = _REL_MAPS.get(id(rels))
        if hit is not None and hit[0] is rels:
            return hit[1]
        built = MappingProxyType({r.key: r for r in rels})
        if len(_REL_MAPS) >= _REL_MAPS_KEPT:
            _REL_MAPS.pop(next(iter(_REL_MAPS)))
        _REL_MAPS[id(rels)] = (rels, built)
        return built

    def relationships_of(self, person_id: int) -> tuple[Relationship, ...]:
        return tuple(r for r in self.relationships if person_id in r.key)

    def seat_holder(self, company_id: int, seat: str) -> int | None:
        for s in self.exec_seats:
            if s.company_id == company_id and s.seat == seat:
                return s.person_id
        return None

    def seat_of(self, person_id: int) -> str | None:
        """The seat a person holds, if any (M8)."""
        for s in self.exec_seats:
            if s.person_id == person_id:
                return s.seat
        return None

    # --- Geography (M9) -------------------------------------------------------------------

    def office(self, office_id: int) -> Office | None:
        return next((o for o in self.offices if o.id == office_id), None)

    def company_offices(self, company_id: int) -> tuple[Office, ...]:
        return tuple(o for o in self.offices if o.company_id == company_id and o.status == "open")

    def regional_market(self, category: str, segment: str, region: str) -> RegionalMarket | None:
        markets = self.regional_markets
        by_key: dict[tuple[str, str, str], RegionalMarket] = from_inputs(
            markets, "regional_market_by_key", lambda: _first_by(markets, _REGIONAL_KEY)
        )
        return by_key.get((category, segment, region))

    def regions_of(self, product_id: int) -> tuple[ProductRegion, ...]:
        regions = self.product_regions
        grouped: dict[int, tuple[ProductRegion, ...]] = from_inputs(
            regions, "regions_by_product", lambda: _grouped(regions, _PRODUCT_ID)
        )
        return grouped.get(product_id, ())

    def product_region(self, product_id: int, region: str) -> ProductRegion | None:
        regions = self.product_regions
        by_key: dict[tuple[int, str], ProductRegion] = from_inputs(
            regions, "region_by_key", lambda: _first_by(regions, _PRODUCT_REGION)
        )
        return by_key.get((product_id, region))

    def regional_segments_of(
        self, product_id: int, region: str | None = None
    ) -> tuple[RegionalSegment, ...]:
        segments = self.regional_segments
        grouped: dict[int, tuple[RegionalSegment, ...]] = from_inputs(
            segments, "regional_segments_by_product", lambda: _grouped(segments, _PRODUCT_ID)
        )
        mine = grouped.get(product_id, ())
        if region is None:
            return mine
        return tuple(s for s in mine if s.region == region)

    # --- Facilities (M12a) ------------------------------------------------------------------

    def facility(self, facility_id: int) -> Facility | None:
        return next((f for f in self.facilities if f.id == facility_id), None)

    def company_facilities(self, company_id: int) -> tuple[Facility, ...]:
        return tuple(
            f for f in self.facilities if f.company_id == company_id and f.status != "closed"
        )

    def contract(self, contract_id: int) -> SupplyContract | None:
        return next((c for c in self.contracts if c.id == contract_id), None)

    def company_contracts(self, company_id: int) -> tuple[SupplyContract, ...]:
        return tuple(c for c in self.contracts if c.company_id == company_id)

    def production_contract(self, contract_id: int) -> ProductionContract | None:
        return next((c for c in self.production_contracts if c.id == contract_id), None)

    def product_contracts(self, product_id: int) -> tuple[ProductionContract, ...]:
        return tuple(c for c in self.production_contracts if c.product_id == product_id)

    def production_of(self, product_id: int) -> ProductionMonth | None:
        return next((p for p in self.production if p.product_id == product_id), None)

    def good_month(self, good: str) -> GoodMonth | None:
        return next((g for g in self.supply if g.good == good), None)

    # --- Research (M11) ---------------------------------------------------------------------

    def research_lead(self, company_id: int, domain: str) -> float:
        for r in self.research_leads:
            if r.company_id == company_id and r.domain == domain:
                return r.lead
        return 0.0

    def research_project(self, project_id: int) -> ResearchProject | None:
        return next((p for p in self.research_projects if p.id == project_id), None)

    def active_projects(self, company_id: int | None = None) -> tuple[ResearchProject, ...]:
        return tuple(
            p
            for p in self.research_projects
            if p.is_active and (company_id is None or p.company_id == company_id)
        )

    def unit_project(self, unit_id: int) -> ResearchProject | None:
        """The active project an org unit works on, if any (a unit does one thing, 11.3)."""
        return next(
            (p for p in self.research_projects if p.is_active and p.unit_id == unit_id), None
        )

    def era_arrival(self, key: str) -> EraArrival | None:
        by_key: dict[str, EraArrival] = from_inputs(
            self.era_arrivals, "by_key", lambda: _first_by(self.era_arrivals, _KEY)
        )
        return by_key.get(key)

    @property
    def player(self) -> CompanyState:
        """The company the player runs (products, people, offices): with a holding company
        formed (M16, 31.2), its operating company, not the holding."""
        if not self.holdings:
            for company in self.companies:
                if company.is_player:
                    return company
        held = {h.company_id for h in self.holdings}
        for company in self.companies:
            if company.is_player and company.id not in held:
                return company
        raise LookupError("game state has no player company")


MEMO_CHECK = False  # M30's debug tests: every derived value is recomputed and compared
_INPUT_MEMO: OrderedDict[tuple[int, ...], tuple[tuple[object, ...], dict[object, Any]]] = (
    OrderedDict()
)
_ONE_INPUT: dict[int, tuple[object, dict[object, Any]]] = {}  # from_inputs: id -> (input, memo)
_INPUT_MEMO_GUARD = threading.Lock()  # the API reads states from several threads
INPUT_MEMO_SIZE: Final = 512  # tunable-exempt: input tuples whose derived values are kept


def from_inputs[T](source: object, key: object, compute: Callable[[], T]) -> T:
    """A value derived from one immutable input alone (a state's tuple: its employments, its
    person states), computed once per input object (M30). Unlike `derived` it outlives the
    state: a state made by `replace` that keeps the tuple keeps its derived values. The
    input is held with its values, so its id cannot be reused while they are kept."""
    hit = _ONE_INPUT.get(id(source))  # the hot path: no lock, no key tuple (atomic reads)
    if hit is None or hit[0] is not source:
        with _INPUT_MEMO_GUARD:
            hit = _ONE_INPUT.get(id(source))
            if hit is None or hit[0] is not source:
                hit = _ONE_INPUT[id(source)] = (source, {})
                while len(_ONE_INPUT) > INPUT_MEMO_SIZE:
                    del _ONE_INPUT[next(iter(_ONE_INPUT))]  # the oldest first
    return _kept(hit[1], key, compute)


def from_all[T](sources: tuple[object, ...], key: object, compute: Callable[[], T]) -> T:
    """`from_inputs` for a value derived from several immutable inputs, kept while every one
    of them is the same object."""
    return _kept(input_memo(sources), key, compute)


def input_memo(sources: tuple[object, ...]) -> dict[object, Any]:
    """The memo `from_all` keeps for these inputs, for a caller that keeps several values in
    it under its own keys (and checks them itself under MEMO_CHECK)."""
    ids = tuple(map(id, sources))
    with _INPUT_MEMO_GUARD:
        hit = _INPUT_MEMO.get(ids)
        if hit is not None and all(a is b for a, b in zip(hit[0], sources, strict=True)):
            _INPUT_MEMO.move_to_end(ids)
        else:
            hit = _INPUT_MEMO[ids] = (sources, {})
            while len(_INPUT_MEMO) > INPUT_MEMO_SIZE:
                _INPUT_MEMO.popitem(last=False)
    return hit[1]


def _kept[T](memo: dict[object, Any], key: object, compute: Callable[[], T]) -> T:
    """The value under `key`, computed (outside any lock: a computation may use other kept
    values) when missing. Two threads may both compute it; they get equal values."""
    if key in memo:
        value: T = memo[key]
        if MEMO_CHECK and compute() != value:
            raise AssertionError(f"input-derived value {key!r} differs from a recompute")
        return value
    value = compute()
    kept: T = memo.setdefault(key, value)
    return kept


def _first_by[T, K](items: tuple[T, ...], key: Callable[[T], K]) -> dict[K, T]:
    out: dict[K, T] = {}
    for x in items:
        out.setdefault(key(x), x)  # the first, as a scan finds it
    return out


def _grouped[T, K](items: tuple[T, ...], key: Callable[[T], K]) -> dict[K, tuple[T, ...]]:
    """Items by key, each group in the items' order (M45: what a filtering scan returns)."""
    out: dict[K, list[T]] = {}
    for x in items:
        out.setdefault(key(x), []).append(x)
    return {k: tuple(v) for k, v in out.items()}


def _staff_by_company(employments: tuple[Employment, ...]) -> dict[int, tuple[Employment, ...]]:
    grouped: dict[int, list[Employment]] = {}
    for e in employments:
        if e.counts_as_staff:
            grouped.setdefault(e.company_id, []).append(e)
    return {k: tuple(v) for k, v in grouped.items()}


def _staff_by_person(employments: tuple[Employment, ...]) -> dict[int, Employment]:
    out: dict[int, Employment] = {}
    for e in employments:
        if e.counts_as_staff:
            out.setdefault(e.person_id, e)
    return out


STATE_FIELDS: Final = (
    "save_meta",
    "turn",
    "companies",
    "people",
    "employments",
    "reveals",
    "searches",
    "candidates",
    "offers",
    "person_states",
    "units",
    "plans",
    "products",
    "product_segments",
    "markets",
    "cap_entries",
    "grants",
    "safes",
    "rounds",
    "term_sheets",
    "seats",
    "pools",
    "rival_effects",
    "rival_moves",
    "approaches",
    "segment_shares",
    "free_agents",
    "relationships",
    "events",
    "storylines",
    "queued",
    "modifiers",
    "exec_seats",
    "authorities",
    "exec_decisions",
    "proposals",
    "pitches",
    "pitch_policies",
    "area_owners",
    "area_decisions",
    "headcount_targets",
    "macro",
    "loans",
    "offices",
    "regional_markets",
    "product_regions",
    "marketing_splits",
    "regional_segments",
    "facilities",
    "supply",
    "contracts",
    "outages",
    "research_leads",
    "research_projects",
    "era_arrivals",
    "era_windows",
    "licenses",
    "production_contracts",
    "production",
    "listings",
    "public_companies",
    "guidance",
    "share_months",
    "ceos",
    "ceo_decisions",
    "rival_listings",
    "target_files",
    "deals",
    "acquisitions",
    "acquired_people",
    "press_moments",
    "promises",
    "credibility",
    "feuds",
    "statements",
    "departures",
    "scores",
    "mode",
    "rankings",
    "quarter_marks",
    "ventures",
    "founder_lives",
    "personal_book",
    "foundations",
    "influence",
    "startup_rounds",
    "angel_stakes",
    "public_holdings",
    "personal_trades",
    "family_offices",
    "wealth_points",
    "market_index",
    "network",
    "ownerships",
    "holdings",
    "stakes",
    "mandates",
    "group_pitches",
    "group_listings",
    "personal_stakes",
    "transfer_flows",
    "commodity_deals",
    "geo_blocks",
    "supplier_licences",
    "desk_studies",
    "projects",
    "holes",
    "refineries",
    "refining_deals",
    "own_supply",
    "fabs",
    "relations",
    "foundry_contracts",
    "mines",
    "mine_deals",
    "rival_bids",
    "tension",
    "seeded_rules",
    "suspensions",
    "licences",
    "variants",
    "entity_listings",
    "sites",
    "exits",
    "geo_notices",
    "chain_companies",
    "world_facilities",
    "world_goods",
    "region_cycles",
    "world_news",
    "rival_deals",
    "rival_mandates",
    "world_offtakes",
    "world_bids",
    "china_lags",
    "family",
    "family_members",
    "platforms",
    "platform_regions",
    "device_runs",
    "platform_listings",
    "platform_reviews",
    "open_sources",
    "standards",
    "product_standards",
    "steering_products",
    "rival_stores",
    "plants",
    "ppas",
    "grid_queue",
    "power_months",
    "grid_outages",
    "region_paths",
    "power_world",
    "designations",
    "designation_warnings",
    "duties",
    "reg_cases",
    "reg_watches",
    "reg_orders",
    "reg_turnover",
    "tool_orders",
    "tool_deliveries",
    "supplier_years",
    "tool_stock",
    "programmes",
    "own_tools",
    "fab_tools",
    "vehicle_specs",
    "cell_plants",
    "charging_networks",
    "cell_lots",
    "vehicle_months",
    "incidents",
    "vehicle_world",
    "med_designs",
    "med_submissions",
    "med_clearances",
    "med_studies",
    "med_coverage",
    "med_adoption",
    "plant_quality",
    "med_inspections",
    "med_recalls",
    "med_drift",
    "dynasty",
    "plant_automations",
    "humanoid_specs",
    "zones",
    "depots",
    "zone_months",
    "robo_incidents",
    "robotics_world",
    "pharma_programmes",
    "pharma_readouts",
    "pharma_reviews",
    "pharma_authorisations",
    "pharma_drugs",
    "pharma_hta",
    "pharma_months",
    "pharma_seeded",
    "pharma_rules",
    "pharma_ira",
    "pharma_plants",
    "pharma_supply",
    "pharma_inspections",
    "pharma_recalls",
    "pharma_assets",
    "pharma_deals",
    "pharma_markets",
    "space",
    "telecom",
    "fx",
    "finserv",
    "media",
    "tenders",
    "gov_bids",
    "protests",
    "gov_contracts",
    "clearances",
    "facility_clearances",
    "controlled_products",
    "defence_records",
    "government_world",
    "next_ids",
    "careers",  # M63: fields added after M56 follow the recorded order (test_m56_substates)
    # M62: appended after M63's careers, in the order they merged
    "rival_strategy",
    "talent",  # M70
    "succession",  # M76
    "scale",  # M78
    "board_room",  # M77
)
GROUPS: Final = (
    "save",
    "companies",
    "people",
    "org",
    "products",
    "finance",
    "rivals",
    "events",
    "executives",
    "automation",
    "macro",
    "regions",
    "facilities",
    "research",
    "production",
    "public",
    "mna",
    "press",
    "modes",
    "founder",
    "investing",
    "group",
    "exploration",
    "refining",
    "fabs",
    "mining",
    "geopolitics",
    "world",
    "family",
    "platforms",
    "power",
    "regulation",
    "equipment",
    "vehicles",
    "medical",
    "dynasty",
    "robotics",
    "pharma",
    "space",
    "telecom",
    "fx",
    "finserv",
    "media",
    "careers",
    "government",
    "ids",
    "strategy",
    "talent",  # M70
    "succession",  # M76
    "scale",  # M78
    "board_room",  # M77
)
GROUP_TYPES: Final[tuple[type, ...]] = (
    SaveSub,
    CompaniesSub,
    PeopleSub,
    OrgSub,
    ProductsSub,
    FinanceSub,
    RivalsSub,
    EventsSub,
    ExecutivesSub,
    AutomationSub,
    MacroSub,
    RegionsSub,
    FacilitiesSub,
    ResearchSub,
    ProductionSub,
    PublicSub,
    MnaSub,
    PressSub,
    ModesSub,
    FounderSub,
    InvestingSub,
    GroupSub,
    ExplorationSub,
    RefiningSub,
    FabsSub,
    MiningSub,
    GeopoliticsSub,
    WorldSub,
    FamilySub,
    PlatformsSub,
    PowerSub,
    RegulationSub,
    EquipmentSub,
    VehiclesSub,
    MedicalSub,
    DynastySub,
    RoboticsSub,
    PharmaSub,
    SpaceSub,
    TelecomSub,
    FxSub,
    FinservSub,
    MediaSub,
    CareersSub,
    GovernmentSub,
    IdsSub,
    StrategySub,
    TalentSub,
    SuccessionSub,
    ScaleSub,
    BoardRoomSub,
)
_GROUP_SLOT: Final = {key: "_g_" + key for key in GROUPS}
GROUP_FIELDS: Final = tuple(
    tuple(
        name
        for name in STATE_FIELDS
        if {
            "save_meta": "save",
            "companies": "companies",
            "people": "people",
            "employments": "people",
            "reveals": "people",
            "searches": "people",
            "candidates": "people",
            "offers": "people",
            "person_states": "people",
            "units": "org",
            "plans": "org",
            "products": "products",
            "product_segments": "products",
            "markets": "products",
            "cap_entries": "finance",
            "grants": "finance",
            "safes": "finance",
            "rounds": "finance",
            "term_sheets": "finance",
            "seats": "finance",
            "pools": "rivals",
            "rival_effects": "rivals",
            "rival_moves": "rivals",
            "approaches": "rivals",
            "segment_shares": "rivals",
            "free_agents": "rivals",
            "relationships": "events",
            "events": "events",
            "storylines": "events",
            "queued": "events",
            "modifiers": "events",
            "exec_seats": "executives",
            "authorities": "executives",
            "exec_decisions": "executives",
            "proposals": "executives",
            "pitches": "executives",
            "pitch_policies": "executives",
            "area_owners": "automation",
            "area_decisions": "automation",
            "headcount_targets": "automation",
            "macro": "macro",
            "loans": "macro",
            "offices": "regions",
            "regional_markets": "regions",
            "product_regions": "regions",
            "marketing_splits": "regions",
            "regional_segments": "regions",
            "facilities": "facilities",
            "supply": "facilities",
            "contracts": "facilities",
            "outages": "facilities",
            "research_leads": "research",
            "research_projects": "research",
            "era_arrivals": "research",
            "era_windows": "research",
            "licenses": "research",
            "production_contracts": "production",
            "production": "production",
            "listings": "public",
            "public_companies": "public",
            "guidance": "public",
            "share_months": "public",
            "ceos": "public",
            "ceo_decisions": "public",
            "rival_listings": "mna",
            "target_files": "mna",
            "deals": "mna",
            "acquisitions": "mna",
            "acquired_people": "mna",
            "press_moments": "press",
            "promises": "press",
            "credibility": "press",
            "feuds": "press",
            "statements": "press",
            "departures": "press",
            "scores": "modes",
            "mode": "modes",
            "rankings": "modes",
            "quarter_marks": "modes",
            "ventures": "modes",
            "founder_lives": "founder",
            "personal_book": "founder",
            "foundations": "founder",
            "influence": "founder",
            "startup_rounds": "investing",
            "angel_stakes": "investing",
            "public_holdings": "investing",
            "personal_trades": "investing",
            "family_offices": "investing",
            "wealth_points": "investing",
            "market_index": "investing",
            "network": "investing",
            "ownerships": "group",
            "holdings": "group",
            "stakes": "group",
            "mandates": "group",
            "group_pitches": "group",
            "group_listings": "group",
            "personal_stakes": "group",
            "transfer_flows": "group",
            "commodity_deals": "group",
            "geo_blocks": "exploration",
            "supplier_licences": "exploration",
            "desk_studies": "exploration",
            "projects": "exploration",
            "holes": "exploration",
            "refineries": "refining",
            "refining_deals": "refining",
            "own_supply": "refining",
            "fabs": "fabs",
            "relations": "fabs",
            "foundry_contracts": "fabs",
            "mines": "mining",
            "mine_deals": "mining",
            "rival_bids": "mining",
            "tension": "geopolitics",
            "seeded_rules": "geopolitics",
            "suspensions": "geopolitics",
            "licences": "geopolitics",
            "variants": "geopolitics",
            "entity_listings": "geopolitics",
            "sites": "geopolitics",
            "exits": "geopolitics",
            "geo_notices": "geopolitics",
            "chain_companies": "world",
            "world_facilities": "world",
            "world_goods": "world",
            "region_cycles": "world",
            "world_news": "world",
            "rival_deals": "world",
            "rival_mandates": "world",
            "world_offtakes": "world",
            "world_bids": "world",
            "china_lags": "world",
            "family": "family",
            "family_members": "family",
            "platforms": "platforms",
            "platform_regions": "platforms",
            "device_runs": "platforms",
            "platform_listings": "platforms",
            "platform_reviews": "platforms",
            "open_sources": "platforms",
            "standards": "platforms",
            "product_standards": "platforms",
            "steering_products": "platforms",
            "rival_stores": "platforms",
            "plants": "power",
            "ppas": "power",
            "grid_queue": "power",
            "power_months": "power",
            "grid_outages": "power",
            "region_paths": "power",
            "power_world": "power",
            "designations": "regulation",
            "designation_warnings": "regulation",
            "duties": "regulation",
            "reg_cases": "regulation",
            "reg_watches": "regulation",
            "reg_orders": "regulation",
            "reg_turnover": "regulation",
            "tool_orders": "equipment",
            "tool_deliveries": "equipment",
            "supplier_years": "equipment",
            "tool_stock": "equipment",
            "programmes": "equipment",
            "own_tools": "equipment",
            "fab_tools": "equipment",
            "vehicle_specs": "vehicles",
            "cell_plants": "vehicles",
            "charging_networks": "vehicles",
            "cell_lots": "vehicles",
            "vehicle_months": "vehicles",
            "incidents": "vehicles",
            "vehicle_world": "vehicles",
            "med_designs": "medical",
            "med_submissions": "medical",
            "med_clearances": "medical",
            "med_studies": "medical",
            "med_coverage": "medical",
            "med_adoption": "medical",
            "plant_quality": "medical",
            "med_inspections": "medical",
            "med_recalls": "medical",
            "med_drift": "medical",
            "dynasty": "dynasty",
            "plant_automations": "robotics",
            "humanoid_specs": "robotics",
            "zones": "robotics",
            "depots": "robotics",
            "zone_months": "robotics",
            "robo_incidents": "robotics",
            "robotics_world": "robotics",
            "pharma_programmes": "pharma",
            "pharma_readouts": "pharma",
            "pharma_reviews": "pharma",
            "pharma_authorisations": "pharma",
            "pharma_drugs": "pharma",
            "pharma_hta": "pharma",
            "pharma_months": "pharma",
            "pharma_seeded": "pharma",
            "pharma_rules": "pharma",
            "pharma_ira": "pharma",
            "pharma_plants": "pharma",
            "pharma_supply": "pharma",
            "pharma_inspections": "pharma",
            "pharma_recalls": "pharma",
            "pharma_assets": "pharma",
            "pharma_deals": "pharma",
            "pharma_markets": "pharma",
            "space": "space",
            "telecom": "telecom",
            "fx": "fx",
            "finserv": "finserv",
            "media": "media",
            "careers": "careers",
            "tenders": "government",
            "gov_bids": "government",
            "protests": "government",
            "gov_contracts": "government",
            "clearances": "government",
            "facility_clearances": "government",
            "controlled_products": "government",
            "defence_records": "government",
            "government_world": "government",
            "next_ids": "ids",
            "rival_strategy": "strategy",
            "talent": "talent",
            "succession": "succession",
            "scale": "scale",
            "board_room": "board_room",
        }.get(name)
        == key
    )
    for key in GROUPS
)
_INIT_FIELDS: Final = frozenset(STATE_FIELDS)
_REQUIRED: Final = frozenset({"save_meta", "turn", "companies"})
_CORE_FIELDS: Final = frozenset({"meta", "turn", "subs", "registry"})
FIELD_GROUP: Final[Mapping[str, int]] = MappingProxyType(
    {
        name: GROUPS.index(group)
        for name, group in {
            "save_meta": "save",
            "companies": "companies",
            "people": "people",
            "employments": "people",
            "reveals": "people",
            "searches": "people",
            "candidates": "people",
            "offers": "people",
            "person_states": "people",
            "units": "org",
            "plans": "org",
            "products": "products",
            "product_segments": "products",
            "markets": "products",
            "cap_entries": "finance",
            "grants": "finance",
            "safes": "finance",
            "rounds": "finance",
            "term_sheets": "finance",
            "seats": "finance",
            "pools": "rivals",
            "rival_effects": "rivals",
            "rival_moves": "rivals",
            "approaches": "rivals",
            "segment_shares": "rivals",
            "free_agents": "rivals",
            "relationships": "events",
            "events": "events",
            "storylines": "events",
            "queued": "events",
            "modifiers": "events",
            "exec_seats": "executives",
            "authorities": "executives",
            "exec_decisions": "executives",
            "proposals": "executives",
            "pitches": "executives",
            "pitch_policies": "executives",
            "area_owners": "automation",
            "area_decisions": "automation",
            "headcount_targets": "automation",
            "macro": "macro",
            "loans": "macro",
            "offices": "regions",
            "regional_markets": "regions",
            "product_regions": "regions",
            "marketing_splits": "regions",
            "regional_segments": "regions",
            "facilities": "facilities",
            "supply": "facilities",
            "contracts": "facilities",
            "outages": "facilities",
            "research_leads": "research",
            "research_projects": "research",
            "era_arrivals": "research",
            "era_windows": "research",
            "licenses": "research",
            "production_contracts": "production",
            "production": "production",
            "listings": "public",
            "public_companies": "public",
            "guidance": "public",
            "share_months": "public",
            "ceos": "public",
            "ceo_decisions": "public",
            "rival_listings": "mna",
            "target_files": "mna",
            "deals": "mna",
            "acquisitions": "mna",
            "acquired_people": "mna",
            "press_moments": "press",
            "promises": "press",
            "credibility": "press",
            "feuds": "press",
            "statements": "press",
            "departures": "press",
            "scores": "modes",
            "mode": "modes",
            "rankings": "modes",
            "quarter_marks": "modes",
            "ventures": "modes",
            "founder_lives": "founder",
            "personal_book": "founder",
            "foundations": "founder",
            "influence": "founder",
            "startup_rounds": "investing",
            "angel_stakes": "investing",
            "public_holdings": "investing",
            "personal_trades": "investing",
            "family_offices": "investing",
            "wealth_points": "investing",
            "market_index": "investing",
            "network": "investing",
            "ownerships": "group",
            "holdings": "group",
            "stakes": "group",
            "mandates": "group",
            "group_pitches": "group",
            "group_listings": "group",
            "personal_stakes": "group",
            "transfer_flows": "group",
            "commodity_deals": "group",
            "geo_blocks": "exploration",
            "supplier_licences": "exploration",
            "desk_studies": "exploration",
            "projects": "exploration",
            "holes": "exploration",
            "refineries": "refining",
            "refining_deals": "refining",
            "own_supply": "refining",
            "fabs": "fabs",
            "relations": "fabs",
            "foundry_contracts": "fabs",
            "mines": "mining",
            "mine_deals": "mining",
            "rival_bids": "mining",
            "tension": "geopolitics",
            "seeded_rules": "geopolitics",
            "suspensions": "geopolitics",
            "licences": "geopolitics",
            "variants": "geopolitics",
            "entity_listings": "geopolitics",
            "sites": "geopolitics",
            "exits": "geopolitics",
            "geo_notices": "geopolitics",
            "chain_companies": "world",
            "world_facilities": "world",
            "world_goods": "world",
            "region_cycles": "world",
            "world_news": "world",
            "rival_deals": "world",
            "rival_mandates": "world",
            "world_offtakes": "world",
            "world_bids": "world",
            "china_lags": "world",
            "family": "family",
            "family_members": "family",
            "platforms": "platforms",
            "platform_regions": "platforms",
            "device_runs": "platforms",
            "platform_listings": "platforms",
            "platform_reviews": "platforms",
            "open_sources": "platforms",
            "standards": "platforms",
            "product_standards": "platforms",
            "steering_products": "platforms",
            "rival_stores": "platforms",
            "plants": "power",
            "ppas": "power",
            "grid_queue": "power",
            "power_months": "power",
            "grid_outages": "power",
            "region_paths": "power",
            "power_world": "power",
            "designations": "regulation",
            "designation_warnings": "regulation",
            "duties": "regulation",
            "reg_cases": "regulation",
            "reg_watches": "regulation",
            "reg_orders": "regulation",
            "reg_turnover": "regulation",
            "tool_orders": "equipment",
            "tool_deliveries": "equipment",
            "supplier_years": "equipment",
            "tool_stock": "equipment",
            "programmes": "equipment",
            "own_tools": "equipment",
            "fab_tools": "equipment",
            "vehicle_specs": "vehicles",
            "cell_plants": "vehicles",
            "charging_networks": "vehicles",
            "cell_lots": "vehicles",
            "vehicle_months": "vehicles",
            "incidents": "vehicles",
            "vehicle_world": "vehicles",
            "med_designs": "medical",
            "med_submissions": "medical",
            "med_clearances": "medical",
            "med_studies": "medical",
            "med_coverage": "medical",
            "med_adoption": "medical",
            "plant_quality": "medical",
            "med_inspections": "medical",
            "med_recalls": "medical",
            "med_drift": "medical",
            "dynasty": "dynasty",
            "plant_automations": "robotics",
            "humanoid_specs": "robotics",
            "zones": "robotics",
            "depots": "robotics",
            "zone_months": "robotics",
            "robo_incidents": "robotics",
            "robotics_world": "robotics",
            "pharma_programmes": "pharma",
            "pharma_readouts": "pharma",
            "pharma_reviews": "pharma",
            "pharma_authorisations": "pharma",
            "pharma_drugs": "pharma",
            "pharma_hta": "pharma",
            "pharma_months": "pharma",
            "pharma_seeded": "pharma",
            "pharma_rules": "pharma",
            "pharma_ira": "pharma",
            "pharma_plants": "pharma",
            "pharma_supply": "pharma",
            "pharma_inspections": "pharma",
            "pharma_recalls": "pharma",
            "pharma_assets": "pharma",
            "pharma_deals": "pharma",
            "pharma_markets": "pharma",
            "space": "space",
            "telecom": "telecom",
            "fx": "fx",
            "finserv": "finserv",
            "media": "media",
            "careers": "careers",
            "tenders": "government",
            "gov_bids": "government",
            "protests": "government",
            "gov_contracts": "government",
            "clearances": "government",
            "facility_clearances": "government",
            "controlled_products": "government",
            "defence_records": "government",
            "government_world": "government",
            "next_ids": "ids",
            "rival_strategy": "strategy",
            "talent": "talent",
            "succession": "succession",
            "scale": "scale",
            "board_room": "board_room",
        }.items()
    }
)
SUBSTATES: Final = SubStateRegistry(
    SubStateSpec(key, kind, kind()) for key, kind in zip(GROUPS, GROUP_TYPES, strict=True)
).freeze()
_GET_GROUPS: Final = attrgetter(*(_GROUP_SLOT[k] for k in GROUPS))
_SET_GROUP: Final = tuple(GameState.__dict__[_GROUP_SLOT[k]].__set__ for k in GROUPS)
_SET_META: Final = CoreState.__dict__["meta"].__set__
_SET_TURN: Final = CoreState.__dict__["turn"].__set__
_SET_SUBS: Final = CoreState.__dict__["subs"].__set__
_SET_REGISTRY: Final = CoreState.__dict__["registry"].__set__
_SET_MEMO: Final = GameState.__dict__["_memo"].__set__
_SAVE: Final = GROUPS.index("save")
_MODES: Final = GROUPS.index("modes")


# The read properties run in C (M56): each field's typed property above is for mypy and
# documentation; at runtime it is `attrgetter("_g_<group>.<field>")`, the same value without a
# Python frame per read.
for _name, _index in FIELD_GROUP.items():
    setattr(GameState, _name, property(attrgetter(f"{_GROUP_SLOT[GROUPS[_index]]}.{_name}")))
del _name, _index


def _rebuild_state(turn: int, groups: tuple[object, ...], meta: CoreMeta) -> GameState:
    new = object.__new__(GameState)
    _assemble(new, turn, groups, meta)
    return new


def core_meta(save_meta: SaveMeta, mode: GameMode | None) -> CoreMeta:
    """sim-core's save metadata, derived from TST's (M56): turn 0 is January 2010 (ADR-0024);
    the first month played is the world's start (world_start_turn)."""
    return CoreMeta(
        name=save_meta.name,
        master_seed=save_meta.master_seed,
        game="tst",
        start_ym=turn_to_ym(0),
        start_turn=world_start_turn(mode),
        status=save_meta.game_state,
    )


def _assemble(
    new: GameState, turn: int, groups: tuple[object, ...], meta: CoreMeta | None = None
) -> None:
    for set_group, value in zip(_SET_GROUP, groups, strict=True):
        set_group(new, value)
    save = groups[_SAVE]
    modes = groups[_MODES]
    _SET_META(new, meta if meta is not None else core_meta(save.save_meta, modes.mode))  # type: ignore[attr-defined]
    _SET_TURN(new, turn)
    _SET_SUBS(new, MappingProxyType(dict(zip(GROUPS, groups, strict=True))))
    _SET_REGISTRY(new, SUBSTATES)
    _SET_MEMO(new, {})


def _copy_state(state: GameState, changes: dict[str, Any]) -> GameState:
    """`replace` for a GameState (M36p's fast path, M56's routing): each change goes to its
    group, which is copied with it; the other groups are shared; `_memo` starts empty."""
    groups = list(_GET_GROUPS(state))
    turn = state.turn
    by_group: dict[int, dict[str, Any]] = {}
    for name, value in changes.items():
        if name == "turn":
            turn = value
            continue
        index = FIELD_GROUP.get(name)
        if index is None:
            raise TypeError(f"GameState has no field {name!r}")
        by_group.setdefault(index, {})[name] = value
    for index, group_changes in by_group.items():
        groups[index] = dataclasses.replace(groups[index], **group_changes)
    keep = None if (_SAVE in by_group or _MODES in by_group) else state.meta
    new = object.__new__(GameState)
    _assemble(new, turn, tuple(groups), keep)
    return new


def state_fields(state: GameState) -> dict[str, Any]:
    """Every field by name, in the recorded order (what GameState(**fields) rebuilds)."""
    return {name: getattr(state, name) for name in STATE_FIELDS}


def replace[D](obj: D, /, **changes: Any) -> D:
    """`dataclasses.replace`, with a fast path for GameState (`_copy_state`); any other
    object, or a change that is not a GameState init field, goes to dataclasses (which
    raises as it always did)."""
    if type(obj) is GameState:
        return _copy_state(obj, changes)  # type: ignore[arg-type,return-value]
    return dataclasses.replace(obj, **changes)  # type: ignore[type-var]


def derived[T](state: GameState, key: object, compute: Callable[[], T]) -> T:
    """A value derived from `state` alone, computed once per state (M30). The value must be
    immutable, or treated as read-only by every caller: it is shared. With MEMO_CHECK on, a
    remembered value is recomputed and must be equal (tests/unit/test_m30_memo.py)."""
    memo = state._memo
    try:
        value: T = memo[key]
    except KeyError:
        value = memo[key] = compute()
        return value
    if MEMO_CHECK and compute() != value:
        raise AssertionError(f"derived value {key!r} differs from a recompute")
    return value


def derived_from[T](
    state: GameState, key: object, inputs: tuple[object, ...], compute: Callable[[], T]
) -> T:
    """`derived` for a value that also reads objects outside the state (the balance, the game
    data, a category's definition; M67r-A, review 11 #26): kept under `key` and the inputs'
    ids, holding the inputs so an id is never reused while the value is kept, and returned
    only for the very same inputs (another balance recomputes)."""
    kept: tuple[tuple[object, ...], T] = derived(
        state, (key, *map(id, inputs)), lambda: (inputs, compute())
    )
    if all(a is b for a, b in zip(kept[0], inputs, strict=True)):
        return kept[1]
    return compute()


def _first_by_id(companies: tuple[CompanyState, ...]) -> dict[int, CompanyState]:
    out: dict[int, CompanyState] = {}
    for c in companies:
        out.setdefault(c.id, c)  # the first, as a scan finds it
    return out


def _ownerships_by_company(ownerships: tuple[Ownership, ...]) -> dict[int, tuple[Ownership, ...]]:
    grouped: dict[int, list[Ownership]] = {}
    for o in ownerships:
        grouped.setdefault(o.company_id, []).append(o)
    return {k: tuple(v) for k, v in grouped.items()}


def ownership_history(state: GameState, company_id: int) -> tuple[Ownership, ...]:
    """Every holding of `company_id`, oldest first (31.1). A company with a parent but no
    recorded history (a save or fixture from before M16) is held by its parent from its
    latest closing, or from turn 0 without one."""
    ownerships = state.ownerships  # M45: kept with the tuple
    by_company: dict[int, tuple[Ownership, ...]] = from_inputs(
        ownerships, "ownerships_by_company", lambda: _ownerships_by_company(ownerships)
    )
    found = by_company.get(company_id)
    if found:
        return found
    parent = state.company(company_id).parent_id
    if parent is None:
        return ()
    closed = max(
        (a.closed_turn for a in state.acquisitions if a.target_id == company_id), default=0
    )
    return (Ownership(id=0, company_id=company_id, owner_id=parent, from_turn=closed),)


def owner_at(state: GameState, company_id: int, turn: int | None = None) -> Ownership | None:
    """The holding that makes another company `company_id`'s direct owner: at `turn`, or now
    (an open holding) when `turn` is None. Two at once is a data error."""
    held = [
        o
        for o in ownership_history(state, company_id)
        if (o.is_open if turn is None else o.covers(turn))
    ]
    if len(held) > 1:
        raise GroupDataError(f"company {company_id} has {len(held)} owners at turn {turn}")
    return held[0] if held else None


def owner_of(state: GameState, company_id: int, turn: int | None = None) -> int:
    """The ultimate owner (31.1; Codex review 4 finding 3): follow direct owners to the top,
    at `turn` or now. A company that owns itself through a chain is a data error."""
    seen = [company_id]
    current = company_id
    while (held := owner_at(state, current, turn)) is not None:
        current = held.owner_id
        if current in seen:
            raise GroupDataError(f"ownership cycle: {' -> '.join(map(str, [*seen, current]))}")
        seen.append(current)
    return current


def owners_now(state: GameState) -> dict[int, int]:
    """`owner_of(state, id)` now for every company, computed once per state (M36p: M34's
    regulation asked it of every company for every regulator and group). Read-only."""
    return derived(
        state, "owners_now", lambda: {c.id: owner_of(state, c.id) for c in state.companies}
    )


def ultimate_owner(state: GameState, company_id: int) -> int:
    """`owner_of(state, company_id)` now, from `owners_now` when the company is in the state."""
    found = owners_now(state).get(company_id)
    return owner_of(state, company_id) if found is None else found


def group_members(state: GameState, root_id: int) -> tuple[GroupMember, ...]:
    """`_group_members`, kept with the companies, holdings and acquisitions it reads (M30:
    once per state; M45: a month makes hundreds of states that keep those three)."""
    return from_all(
        (state.companies, state.ownerships, state.acquisitions),
        ("group_members", root_id),
        lambda: _group_members(state, root_id),
    )


def _group_members(state: GameState, root_id: int) -> tuple[GroupMember, ...]:
    """Every company ever inside `root_id`'s group, at any depth, with the run of turns it was
    inside (31.1): a company enters when it is bought or when its owner enters, and leaves when
    its holding ends or its owner leaves. Ordered by depth, then start, then company id, so
    each owner comes before what it owns. A company bought, sold and bought again appears
    once per run."""
    owned_by: dict[int, list[Ownership]] = {}
    for company in state.companies:
        for o in ownership_history(state, company.id):
            owned_by.setdefault(o.owner_id, []).append(o)
    out: list[GroupMember] = []
    root_steps: tuple[tuple[int, Fraction], ...] = ((_BEFORE_TIME, Fraction(1)),)
    frontier: list[tuple[int, int, int | None, int, bool, tuple[tuple[int, Fraction], ...]]] = [
        (root_id, _BEFORE_TIME, None, 0, False, root_steps)
    ]
    while frontier:
        owner, w_start, w_end, depth, w_cc, w_steps = frontier.pop(0)
        for o in sorted(owned_by.get(owner, ()), key=lambda x: (x.from_turn, x.company_id, x.id)):
            if o.company_id == root_id:
                raise GroupDataError(f"ownership cycle through company {root_id}")
            start = max(o.from_turn, w_start)
            ends = [e for e in (o.to_turn, w_end) if e is not None]
            end = min(ends) if ends else None
            if end is not None and end < start:
                continue
            if end == start and o.end_reason in EQUITY_ENDS and o.to_turn == start:
                continue  # passed on the turn it arrived (a transfer to the holding company)
            cc = (o.common_control and start == o.from_turn) or (w_cc and start == w_start)
            steps = _effective_steps(o, w_steps, start)
            out.append(GroupMember(o.company_id, owner, start, end, o, depth + 1, cc, steps))
            if depth + 1 > len(state.companies):
                raise GroupDataError(f"ownership cycle below company {root_id}")
            frontier.append((o.company_id, start, end, depth + 1, cc, steps))
    return tuple(sorted(out, key=lambda m: (m.depth, m.start, m.company_id)))


def _effective_steps(
    o: Ownership, parent: tuple[tuple[int, Fraction], ...], start: int
) -> tuple[tuple[int, Fraction], ...]:
    """The root's effective stake in `o`'s company from `start`: the owner's effective stake
    x this holding's stake, at each turn either changes (31.3)."""
    turns = sorted(
        {start, *(t for t, _ in parent if t > start), *(t for t, *_ in o.rebases if t > start)}
    )
    out: list[tuple[int, Fraction]] = []
    for t in turns:
        owner_e = Fraction(1)
        for pt, e in parent:
            if pt <= t:
                owner_e = e
        e = owner_e * Fraction(o.stake_at(t), FULL_STAKE_BP)
        if not out or out[-1][1] != e:
            out.append((t, e))
    return tuple(out)


def group_companies(
    state: GameState, root_id: int, turn: int | None = None
) -> tuple[CompanyState, ...]:
    """The root and every company whose ultimate owner is the root (31.1; Codex review 4
    findings 2 and 3), at any depth: at `turn` by ownership history (a failed or sold company
    keeps its earlier periods), or now (open holdings of companies still alive) when `turn`
    is None. The root first, then by depth and company id."""
    members = group_members(state, root_id)
    if turn is None:
        ids = [m.company_id for m in members if m.end is None]
        chosen = [state.company(c) for c in ids if state.company(c).alive]
    else:
        ids = [
            m.company_id for m in members if m.start <= turn and (m.end is None or turn <= m.end)
        ]
        chosen = [state.company(c) for c in ids]
    unique: dict[int, CompanyState] = {}
    for c in chosen:
        unique.setdefault(c.id, c)
    return (state.company(root_id), *unique.values())


def player_companies(state: GameState) -> tuple[CompanyState, ...]:
    """The companies the player runs directly (ADR-0020): the player's company, and with a
    holding company formed (M16, 31.2) the holding too. Subsidiaries are run by their own
    CEOs under mandates (31.4). New code uses this wherever "the player" is meant."""
    held = holding_of(state)
    if held is None:
        return (state.player,)
    return (state.player, state.company(held.company_id))


def holding_of(state: GameState) -> Holding | None:
    """The player's holding company, if formed (31.2)."""
    return state.holdings[-1] if state.holdings else None


def listed_id(state: GameState) -> int:
    """The player's listed entity: the holding company once formed (it took the listing and
    the cap table, 31.2), else the player's company."""
    held = holding_of(state)
    return held.company_id if held is not None else state.player.id


def company_cash(balances: LedgerBalances, company_id: int) -> Cents:
    """Cash for a company is the balance of its 1000_cash account."""
    return account_balance(balances, company_id, CASH)


# --- Updating tuples by key (each returns a new GameState) -----------------------------------


def _upsert[T](items: tuple[T, ...], item: T, key: Callable[[T], Any]) -> tuple[T, ...]:
    """`items` (sorted by key, keys unique) with `item` replacing the one with its key, or
    inserted in order. A binary search instead of a re-sort: phases update people one at a
    time (M6 sub-task 0)."""
    k = key(item)
    i = bisect_left(items, k, key=key)
    if i < len(items) and key(items[i]) == k:
        return (*items[:i], item, *items[i + 1 :])
    return (*items[:i], item, *items[i:])


def with_person(state: GameState, person: Person) -> GameState:
    return replace(state, people=_upsert(state.people, person, lambda p: p.id))


def with_ownership(state: GameState, ownership: Ownership) -> GameState:
    """Insert or replace one holding (31.1); id 0 takes the next free id."""
    if ownership.id == 0:
        ownership = replace(ownership, id=max((o.id for o in state.ownerships), default=0) + 1)
    return replace(state, ownerships=_upsert(state.ownerships, ownership, lambda o: o.id))


def with_stake(state: GameState, stake: Stake) -> GameState:
    """Insert or replace one stake (31.5); id 0 takes the next free id."""
    if stake.id == 0:
        stake = replace(stake, id=max((x.id for x in state.stakes), default=0) + 1)
    return replace(state, stakes=_upsert(state.stakes, stake, lambda x: x.id))


def group_listing(state: GameState, company_id: int) -> GroupListing | None:
    return next((x for x in state.group_listings if x.company_id == company_id), None)


def with_flow(state: GameState, flow: TransferFlow) -> GameState:
    if flow.id == 0:
        flow = replace(flow, id=max((f.id for f in state.transfer_flows), default=0) + 1)
    return replace(state, transfer_flows=_upsert(state.transfer_flows, flow, lambda f: f.id))


def mandate_of(state: GameState, company_id: int) -> Mandate | None:
    return next((m for m in state.mandates if m.company_id == company_id), None)


def with_mandate(state: GameState, mandate: Mandate) -> GameState:
    return replace(state, mandates=_upsert(state.mandates, mandate, lambda m: m.company_id))


def with_group_pitch(state: GameState, pitch: GroupPitch) -> GameState:
    if pitch.id == 0:
        pitch = replace(pitch, id=max((p.id for p in state.group_pitches), default=0) + 1)
    return replace(state, group_pitches=_upsert(state.group_pitches, pitch, lambda p: p.id))


def open_stakes(state: GameState, owner_id: int | None = None) -> tuple[Stake, ...]:
    return tuple(
        x for x in state.stakes if x.is_open and (owner_id is None or x.owner_id == owner_id)
    )


def with_holding(state: GameState, holding: Holding) -> GameState:
    return replace(state, holdings=_upsert(state.holdings, holding, lambda h: h.company_id))


def with_company(state: GameState, company: CompanyState) -> GameState:
    return replace(state, companies=_upsert(state.companies, company, lambda c: c.id))


def with_companies(state: GameState, companies: list[CompanyState]) -> GameState:
    """Many companies in one state update (M45: month-end histories wrote one at a time)."""
    if not companies:
        return state
    return replace(state, companies=_upsert_many(state.companies, companies, lambda c: c.id))


def with_employment(state: GameState, employment: Employment) -> GameState:
    return replace(state, employments=_upsert(state.employments, employment, lambda e: e.id))


def with_reveal(state: GameState, reveal: RevealState) -> GameState:
    return replace(
        state,
        reveals=_upsert(state.reveals, reveal, _REVEAL_KEY),
    )


def with_search(state: GameState, search: Search) -> GameState:
    return replace(state, searches=_upsert(state.searches, search, lambda s: s.id))


def with_people_batch(
    state: GameState,
    people: list[Person],
    candidates: list[Candidate],
    reveals: list[RevealState],
) -> GameState:
    """`with_person`, `with_candidate` and `with_reveal` for each item in order, as one
    rebuild of each tuple (M30: a search's batch)."""
    return replace(
        state,
        people=_upsert_many(state.people, people, _ID),
        candidates=_upsert_many(state.candidates, candidates, _PERSON_ID),
        reveals=_upsert_many(state.reveals, reveals, _REVEAL_KEY),
    )


def with_candidate(state: GameState, candidate: Candidate) -> GameState:
    return replace(state, candidates=_upsert(state.candidates, candidate, lambda c: c.person_id))


def with_offer(state: GameState, offer: Offer) -> GameState:
    return replace(state, offers=_upsert(state.offers, offer, lambda o: o.id))


def with_unit(state: GameState, unit: OrgUnit) -> GameState:
    return replace(state, units=_upsert(state.units, unit, lambda u: u.id))


def with_plan(state: GameState, plan: HiringPlan) -> GameState:
    return replace(state, plans=_upsert(state.plans, plan, lambda p: p.id))


def with_product(state: GameState, product: Product) -> GameState:
    return replace(state, products=_upsert(state.products, product, lambda p: p.id))


def with_product_segment(state: GameState, segment: ProductSegment) -> GameState:
    return replace(
        state,
        product_segments=_upsert(
            state.product_segments, segment, lambda s: (s.product_id, s.segment)
        ),
    )


def with_market(state: GameState, market: MarketSegment) -> GameState:
    return replace(state, markets=_upsert(state.markets, market, lambda m: (m.category, m.segment)))


def with_cap_entry(state: GameState, entry: CapEntry) -> GameState:
    return replace(state, cap_entries=_upsert(state.cap_entries, entry, lambda e: e.id))


def with_grant(state: GameState, grant: OptionGrant) -> GameState:
    return replace(state, grants=_upsert(state.grants, grant, lambda g: g.id))


def with_safe(state: GameState, safe: Safe) -> GameState:
    return replace(state, safes=_upsert(state.safes, safe, lambda s: s.id))


def with_round(state: GameState, funding_round: FundingRound) -> GameState:
    return replace(state, rounds=_upsert(state.rounds, funding_round, lambda r: r.id))


def with_term_sheet(state: GameState, sheet: TermSheet) -> GameState:
    return replace(state, term_sheets=_upsert(state.term_sheets, sheet, lambda t: t.id))


def with_pool(state: GameState, pool: WorkforcePool) -> GameState:
    return replace(state, pools=_upsert(state.pools, pool, lambda p: (p.company_id, p.function)))


def with_rival_effect(state: GameState, effect: RivalEffect) -> GameState:
    return replace(state, rival_effects=_upsert(state.rival_effects, effect, lambda e: e.id))


def with_rival_move(state: GameState, move: RivalMove) -> GameState:
    return replace(state, rival_moves=_upsert(state.rival_moves, move, lambda m: m.id))


def with_approach(state: GameState, approach: PoachApproach) -> GameState:
    return replace(state, approaches=_upsert(state.approaches, approach, lambda a: a.id))


def with_free_agent(state: GameState, agent: FreeAgent) -> GameState:
    return replace(state, free_agents=_upsert(state.free_agents, agent, lambda a: a.person_id))


def with_reveals(state: GameState, reveals: list[RevealState]) -> GameState:
    """`with_reveal` for each, in order, as one rebuild (M30)."""
    if not reveals:
        return state
    return replace(state, reveals=_upsert_many(state.reveals, reveals, _REVEAL_KEY))


def with_free_agents(state: GameState, agents: list[FreeAgent]) -> GameState:
    """`with_free_agent` for each, in order, as one rebuild (M30)."""
    if not agents:
        return state
    return replace(state, free_agents=_upsert_many(state.free_agents, agents, _PERSON_ID))


def with_candidates(state: GameState, candidates: list[Candidate]) -> GameState:
    """`with_candidate` for each, in order, as one rebuild (M30)."""
    if not candidates:
        return state
    return replace(state, candidates=_upsert_many(state.candidates, candidates, _PERSON_ID))


def with_event(state: GameState, event: GameEvent) -> GameState:
    return replace(state, events=_upsert(state.events, event, lambda e: e.id))


def with_storyline(state: GameState, story: Storyline) -> GameState:
    return replace(state, storylines=_upsert(state.storylines, story, lambda s: s.id))


def with_marketing_split(
    state: GameState, product_id: int, shares: tuple[MarketingSplit, ...]
) -> GameState:
    """Replace a product's marketing split by region (23.5); () returns it to the default."""
    rest = tuple(m for m in state.marketing_splits if m.product_id != product_id)
    return replace(
        state,
        marketing_splits=tuple(sorted((*rest, *shares), key=lambda m: (m.product_id, m.region))),
    )


def with_authority(state: GameState, authority: Authority) -> GameState:
    return replace(
        state,
        authorities=_upsert(state.authorities, authority, lambda a: (a.company_id, a.seat)),
    )


def with_exec_decision(state: GameState, decision: ExecDecision) -> GameState:
    return replace(state, exec_decisions=_upsert(state.exec_decisions, decision, lambda d: d.id))


def with_pitch(state: GameState, pitch: Pitch) -> GameState:
    return replace(state, pitches=_upsert(state.pitches, pitch, lambda p: p.id))


def with_pitch_policy(state: GameState, policy: PitchPolicy) -> GameState:
    return replace(
        state, pitch_policies=_upsert(state.pitch_policies, policy, lambda p: p.company_id)
    )


def with_area_owner(state: GameState, owner: AreaOwner) -> GameState:
    return replace(
        state, area_owners=_upsert(state.area_owners, owner, lambda o: (o.company_id, o.area))
    )


def without_area_owner(state: GameState, company_id: int, area: str) -> GameState:
    kept = tuple(o for o in state.area_owners if (o.company_id, o.area) != (company_id, area))
    return replace(state, area_owners=kept)


def with_headcount_target(state: GameState, target: HeadcountTarget) -> GameState:
    """Set a unit's target in a role; a target of 0 removes it (M27b)."""
    key = (target.company_id, target.unit_id, target.role)
    rest = tuple(t for t in state.headcount_targets if (t.company_id, t.unit_id, t.role) != key)
    kept = (*rest, target) if target.target > 0 else rest
    return replace(
        state,
        headcount_targets=tuple(sorted(kept, key=lambda t: (t.company_id, t.unit_id, t.role))),
    )


def with_area_decisions(state: GameState, decisions: list[AreaDecision]) -> GameState:
    return replace(
        state,
        area_decisions=_upsert_many(
            state.area_decisions, decisions, lambda d: (d.company_id, d.turn, d.seq)
        ),
    )


def with_proposal(state: GameState, proposal: Proposal) -> GameState:
    return replace(state, proposals=_upsert(state.proposals, proposal, lambda p: p.id))


def with_modifier(state: GameState, modifier: Modifier) -> GameState:
    return replace(state, modifiers=_upsert(state.modifiers, modifier, lambda m: m.id))


def with_queued(state: GameState, queued: QueuedEvent) -> GameState:
    return replace(state, queued=_upsert(state.queued, queued, lambda q: q.id))


def with_relationship(state: GameState, rel: Relationship) -> GameState:
    return replace(state, relationships=_upsert(state.relationships, rel, lambda r: r.key))


def with_segment_share(state: GameState, share: SegmentShare) -> GameState:
    return replace(
        state,
        segment_shares=_upsert(state.segment_shares, share, lambda s: (s.product_id, s.segment)),
    )


def with_segment_shares(state: GameState, shares: list[SegmentShare]) -> GameState:
    """Many segment shares in one state update (M45: phase 11 wrote one at a time)."""
    if not shares:
        return state
    return replace(
        state,
        segment_shares=_upsert_many(
            state.segment_shares, shares, lambda s: (s.product_id, s.segment)
        ),
    )


def with_loan(state: GameState, loan: Loan) -> GameState:
    return replace(state, loans=_upsert(state.loans, loan, lambda x: x.id))


def with_seat(state: GameState, seat: BoardSeat) -> GameState:
    return replace(state, seats=_upsert(state.seats, seat, lambda s: s.id))


def with_person_state(state: GameState, person_state: PersonState) -> GameState:
    return replace(
        state, person_states=_upsert(state.person_states, person_state, lambda p: p.person_id)
    )


def with_person_states(state: GameState, person_states: list[PersonState]) -> GameState:
    """`with_person_state` for many at once: one rebuild (M14 turn time)."""
    if not person_states:
        return state
    return replace(
        state,
        person_states=_upsert_many(state.person_states, person_states, lambda p: p.person_id),
    )


def with_exec_seat(state: GameState, seat: ExecSeat) -> GameState:
    return replace(
        state, exec_seats=_upsert(state.exec_seats, seat, lambda s: (s.company_id, s.seat))
    )


def with_office(state: GameState, office: Office) -> GameState:
    return replace(state, offices=_upsert(state.offices, office, lambda o: o.id))


def with_all_markets(
    state: GameState, markets: list[MarketSegment], regional: list[RegionalMarket]
) -> GameState:
    """`with_market` and `with_regional_market` for every market, in order (M30): one
    rebuild each. When the new items have the old ones' keys in the same places, sorted and
    unique (as `_upsert` keeps them), that is the upserts' result; otherwise the upserts."""
    if _same_keys(state.markets, markets, _MARKET_KEY):
        state = replace(state, markets=tuple(markets))
    else:
        for m in markets:
            state = with_market(state, m)
    if _same_keys(state.regional_markets, regional, _REGIONAL_KEY):
        state = replace(state, regional_markets=tuple(regional))
    else:
        for r in regional:
            state = with_regional_market(state, r)
    return state


def _same_keys[T](old: Sequence[T], new: Sequence[T], key: Callable[[T], Any]) -> bool:
    keys = [key(x) for x in new]
    return keys == [key(x) for x in old] and all(a < b for a, b in pairwise(keys))


def with_regional_market(state: GameState, market: RegionalMarket) -> GameState:
    return replace(
        state,
        regional_markets=_upsert(
            state.regional_markets, market, lambda m: (m.category, m.segment, m.region)
        ),
    )


def with_product_region(state: GameState, region: ProductRegion) -> GameState:
    return replace(
        state,
        product_regions=_upsert(state.product_regions, region, lambda r: (r.product_id, r.region)),
    )


def _upsert_many[T](items: tuple[T, ...], new: list[T], key: Callable[[T], Any]) -> tuple[T, ...]:
    """`items` (sorted by key, keys unique) with every item of `new` upserted: one rebuild."""
    if not new:
        return items
    out = list(items)
    for item in new:
        k = key(item)
        i = bisect_left(out, k, key=key)
        if i < len(out) and key(out[i]) == k:
            out[i] = item
        else:
            out.insert(i, item)
    return tuple(out)


def with_segments(
    state: GameState,
    home: list[ProductSegment],
    regional: list[RegionalSegment],
) -> GameState:
    """Many product segments (home and other regions) in one state update (M12b: the market
    phase writes a whole market segment at once)."""
    if not home and not regional:
        return state
    return replace(
        state,
        product_segments=_upsert_many(
            state.product_segments, home, lambda s: (s.product_id, s.segment)
        ),
        regional_segments=_upsert_many(
            state.regional_segments, regional, lambda s: (s.product_id, s.region, s.segment)
        ),
    )


def with_regional_segment(state: GameState, seg: RegionalSegment) -> GameState:
    return replace(
        state,
        regional_segments=_upsert(
            state.regional_segments, seg, lambda s: (s.product_id, s.region, s.segment)
        ),
    )


def with_mine(state: GameState, mine: Mine) -> GameState:
    return replace(state, mines=_upsert(state.mines, mine, lambda m: m.id))


def with_mine_deal(state: GameState, deal: MineDeal) -> GameState:
    return replace(state, mine_deals=_upsert(state.mine_deals, deal, lambda d: d.id))


def with_rival_bid(state: GameState, bid: RivalBid) -> GameState:
    return replace(state, rival_bids=_upsert(state.rival_bids, bid, lambda b: b.id))


def with_facility(state: GameState, facility: Facility) -> GameState:
    return replace(state, facilities=_upsert(state.facilities, facility, lambda f: f.id))


def with_contract(state: GameState, contract: SupplyContract) -> GameState:
    return replace(state, contracts=_upsert(state.contracts, contract, lambda c: c.id))


def with_commodity_deal(state: GameState, deal: CommodityDeal) -> GameState:
    return replace(state, commodity_deals=_upsert(state.commodity_deals, deal, lambda d: d.id))


def with_licence(state: GameState, licence: Licence) -> GameState:
    return replace(state, licences=_upsert(state.licences, licence, lambda x: x.id))


def with_variant(state: GameState, variant: Variant) -> GameState:
    return replace(state, variants=_upsert(state.variants, variant, lambda x: x.product_id))


def with_site(state: GameState, site: Site) -> GameState:
    return replace(state, sites=_upsert(state.sites, site, lambda x: (x.kind, x.id)))


def with_relation(state: GameState, relation: Relation) -> GameState:
    return replace(state, relations=_upsert(state.relations, relation, lambda r: r.counterparty))


def with_foundry_contract(state: GameState, contract: FoundryContract) -> GameState:
    return replace(
        state, foundry_contracts=_upsert(state.foundry_contracts, contract, lambda c: c.id)
    )


def with_refinery(state: GameState, refinery: Refinery) -> GameState:
    return replace(state, refineries=_upsert(state.refineries, refinery, lambda r: r.facility_id))


def with_refining_deal(state: GameState, deal: RefiningDeal) -> GameState:
    return replace(state, refining_deals=_upsert(state.refining_deals, deal, lambda d: d.id))


def with_fab(state: GameState, fab: Fab) -> GameState:
    return replace(state, fabs=_upsert(state.fabs, fab, lambda f: f.facility_id))


def with_plant(state: GameState, plant: Plant) -> GameState:  # M32 (46.2)
    return replace(state, plants=_upsert(state.plants, plant, lambda p: p.facility_id))


def with_ppa(state: GameState, ppa: Ppa) -> GameState:  # M32 (46.2)
    return replace(state, ppas=_upsert(state.ppas, ppa, lambda p: p.id))


def with_queue_entry(state: GameState, entry: QueueEntry) -> GameState:  # M32 (46.3)
    return replace(state, grid_queue=_upsert(state.grid_queue, entry, lambda q: q.id))


def with_production_contract(state: GameState, contract: ProductionContract) -> GameState:
    return replace(
        state,
        production_contracts=_upsert(state.production_contracts, contract, lambda c: c.id),
    )


def with_outage(state: GameState, outage: Outage) -> GameState:
    return replace(state, outages=_upsert(state.outages, outage, lambda o: o.id))


def with_research_lead(state: GameState, lead: ResearchLead) -> GameState:
    return replace(
        state,
        research_leads=_upsert(state.research_leads, lead, lambda r: (r.company_id, r.domain)),
    )


def with_research_project(state: GameState, project: ResearchProject) -> GameState:
    return replace(
        state, research_projects=_upsert(state.research_projects, project, lambda p: p.id)
    )


def with_era_window(state: GameState, window: EraWindow) -> GameState:
    return replace(
        state,
        era_windows=_upsert(state.era_windows, window, lambda w: (w.era_key, w.company_id)),
    )


def with_era_arrival(state: GameState, arrival: EraArrival) -> GameState:
    return replace(state, era_arrivals=_upsert(state.era_arrivals, arrival, lambda a: a.key))


def with_license(state: GameState, licence: License) -> GameState:
    return replace(state, licenses=_upsert(state.licenses, licence, lambda x: x.id))


# --- M13 (formulas.md 25) ----------------------------------------------------------------------


def listing_of(state: GameState, company_id: int) -> Listing | None:
    return next((x for x in state.listings if x.company_id == company_id), None)


def public_of(state: GameState, company_id: int) -> PublicCompany | None:
    return next((x for x in state.public_companies if x.company_id == company_id), None)


def ceo_of(state: GameState, company_id: int) -> Ceo | None:
    """The company's serving CEO, if one was appointed (25.6)."""
    return next((c for c in state.ceos if c.company_id == company_id and c.active), None)


def guidance_for(state: GameState, company_id: int, quarter_turn: int) -> Guidance | None:
    return next(
        (
            g
            for g in state.guidance
            if g.company_id == company_id and g.quarter_turn == quarter_turn
        ),
        None,
    )


def with_listing(state: GameState, listing: Listing) -> GameState:
    return replace(state, listings=_upsert(state.listings, listing, lambda x: x.company_id))


def with_public(state: GameState, public: PublicCompany) -> GameState:
    return replace(
        state, public_companies=_upsert(state.public_companies, public, lambda x: x.company_id)
    )


def with_guidance(state: GameState, guidance: Guidance) -> GameState:
    return replace(
        state,
        guidance=_upsert(state.guidance, guidance, lambda g: (g.company_id, g.quarter_turn)),
    )


def with_share_month(state: GameState, month: ShareMonth) -> GameState:
    return replace(
        state, share_months=_upsert(state.share_months, month, lambda m: (m.company_id, m.turn))
    )


def with_ceo(state: GameState, ceo: Ceo) -> GameState:
    return replace(state, ceos=_upsert(state.ceos, ceo, lambda c: c.id))


def with_ceo_decision(state: GameState, decision: CeoDecision) -> GameState:
    return replace(state, ceo_decisions=_upsert(state.ceo_decisions, decision, lambda d: d.id))


# --- M14 (28): mergers and acquisitions ----------------------------------------------------


def with_rival_listing(state: GameState, listing: RivalListing) -> GameState:
    return replace(
        state, rival_listings=_upsert(state.rival_listings, listing, lambda x: x.company_id)
    )


def with_target_file(state: GameState, file: TargetFile) -> GameState:
    return replace(
        state,
        target_files=_upsert(state.target_files, file, lambda f: (f.acquirer_id, f.target_id)),
    )


def with_deal(state: GameState, deal: Deal) -> GameState:
    return replace(state, deals=_upsert(state.deals, deal, lambda d: d.id))


def with_acquisition(state: GameState, acquisition: Acquisition) -> GameState:
    return replace(
        state, acquisitions=_upsert(state.acquisitions, acquisition, lambda a: a.deal_id)
    )


def with_acquired_person(state: GameState, person: AcquiredPerson) -> GameState:
    return replace(
        state, acquired_people=_upsert(state.acquired_people, person, lambda p: p.person_id)
    )


def without_acquired_person(state: GameState, person_id: int) -> GameState:
    return replace(
        state, acquired_people=tuple(p for p in state.acquired_people if p.person_id != person_id)
    )


def target_file(state: GameState, acquirer_id: int, target_id: int) -> TargetFile | None:
    return next(
        (f for f in state.target_files if (f.acquirer_id, f.target_id) == (acquirer_id, target_id)),
        None,
    )


def rival_listing(state: GameState, company_id: int) -> RivalListing | None:
    return next((x for x in state.rival_listings if x.company_id == company_id), None)


# --- M14b (formulas.md 29) ---------------------------------------------------------------------


def credibility_of(state: GameState, company_id: int) -> Credibility | None:
    return next((c for c in state.credibility if c.company_id == company_id), None)


def feud_of(state: GameState, company_id: int, rival_id: int) -> Feud | None:
    return next(
        (f for f in state.feuds if f.company_id == company_id and f.rival_id == rival_id), None
    )


def with_press_moment(state: GameState, moment: PressMoment) -> GameState:
    return replace(state, press_moments=_upsert(state.press_moments, moment, lambda m: m.id))


def with_promise(state: GameState, promise: Promise) -> GameState:
    return replace(state, promises=_upsert(state.promises, promise, lambda p: p.id))


def life_of(state: GameState, person_id: int) -> FounderLife | None:
    """A founder's life record (M24, 32.1); None before their first month."""
    i = bisect_left(state.founder_lives, person_id, key=attrgetter("person_id"))
    lives = state.founder_lives
    return lives[i] if i < len(lives) and lives[i].person_id == person_id else None


def with_life(state: GameState, life: FounderLife) -> GameState:
    return replace(state, founder_lives=_upsert(state.founder_lives, life, attrgetter("person_id")))


def foundation_of(state: GameState, person_id: int) -> Foundation | None:
    return next((f for f in state.foundations if f.person_id == person_id), None)


def with_foundation(state: GameState, foundation: Foundation) -> GameState:
    return replace(
        state, foundations=_upsert(state.foundations, foundation, attrgetter("person_id"))
    )


def influence_of(state: GameState, company_id: int, region: str) -> Influence | None:
    return next(
        (i for i in state.influence if i.company_id == company_id and i.region == region), None
    )


def with_influence(state: GameState, record: Influence) -> GameState:
    return replace(
        state, influence=_upsert(state.influence, record, lambda i: (i.company_id, i.region))
    )


# --- M26 (37): the founder's investments --------------------------------------------------


def next_record_id(items: tuple[Any, ...]) -> int:
    """The next id for an M26 record kept by id: never reused, as records are never removed."""
    return max((i.id for i in items), default=0) + 1


def with_startup_round(state: GameState, record: StartupRound) -> GameState:
    return replace(state, startup_rounds=_upsert(state.startup_rounds, record, _ID))


def rounds_of(state: GameState, company_id: int) -> list[StartupRound]:
    return [r for r in state.startup_rounds if r.company_id == company_id]


def with_angel_stake(state: GameState, stake: AngelStake) -> GameState:
    return replace(state, angel_stakes=_upsert(state.angel_stakes, stake, _ID))


def angel_stake_of(state: GameState, person_id: int, company_id: int) -> AngelStake | None:
    return next(
        (
            s
            for s in state.angel_stakes
            if s.person_id == person_id and s.company_id == company_id and s.status == "open"
        ),
        None,
    )


def holding_in(state: GameState, person_id: int, company_id: int) -> PublicHolding | None:
    return next(
        (
            h
            for h in state.public_holdings
            if h.person_id == person_id and h.company_id == company_id
        ),
        None,
    )


def with_public_holding(state: GameState, holding: PublicHolding) -> GameState:
    return replace(
        state,
        public_holdings=_upsert(
            state.public_holdings, holding, lambda h: (h.person_id, h.company_id)
        ),
    )


def with_trade(state: GameState, trade: PersonalTrade) -> GameState:
    return replace(state, personal_trades=_upsert(state.personal_trades, trade, _ID))


def family_office_of(state: GameState, person_id: int) -> FamilyOffice | None:
    return next((f for f in state.family_offices if f.person_id == person_id), None)


def with_family_office(state: GameState, office: FamilyOffice) -> GameState:
    return replace(
        state,
        family_offices=_upsert(state.family_offices, office, attrgetter("person_id")),
    )


def with_wealth_point(state: GameState, point: WealthPoint) -> GameState:
    return replace(state, wealth_points=(*state.wealth_points, point))


def with_network(state: GameState, entries: list[NetworkEntry], keep: int) -> GameState:
    """`entries` join the founder's network; only the `keep` most recent stay (37.2)."""
    if not entries:
        return state
    merged = {e.person_id: e for e in state.network}
    merged.update({e.person_id: e for e in entries})
    kept = sorted(merged.values(), key=lambda e: (e.turn, e.person_id))[-keep:]
    return replace(state, network=tuple(sorted(kept, key=lambda e: e.person_id)))


def with_index_point(state: GameState, point: IndexPoint, keep: int) -> GameState:
    return replace(state, market_index=(*state.market_index, point)[-keep:])


def with_personal_entries(state: GameState, *entries: PersonalEntry) -> GameState:
    return replace(state, personal_book=(*state.personal_book, *entries)) if entries else state


def with_credibility(state: GameState, cred: Credibility) -> GameState:
    return replace(state, credibility=_upsert(state.credibility, cred, lambda c: c.company_id))


def with_feud(state: GameState, feud: Feud) -> GameState:
    return replace(state, feuds=_upsert(state.feuds, feud, lambda f: (f.company_id, f.rival_id)))


def with_statement(state: GameState, statement: Statement) -> GameState:
    return replace(state, statements=_upsert(state.statements, statement, lambda s: s.id))


# --- M36 (formulas.md 45): the family ---------------------------------------------------------


def family_member(state: GameState, person_id: int) -> FamilyMember | None:
    for m in state.family_members:
        if m.person_id == person_id:
            return m
    return None


def with_family_member(state: GameState, member: FamilyMember) -> GameState:
    return replace(
        state,
        family_members=_upsert(state.family_members, member, attrgetter("person_id")),
    )


def with_family(state: GameState, family: Family | None) -> GameState:
    return replace(state, family=family)


def family_partner(state: GameState) -> FamilyMember | None:
    """The current head's partner, if any (45.1)."""
    family = state.family
    if family is None:
        return None
    for m in state.family_members:
        if m.relation == PARTNER and m.head_id == family.head_id:
            return m
    return None
