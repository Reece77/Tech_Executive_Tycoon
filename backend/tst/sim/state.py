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
from typing import Any, Final

from simcore.kernel.money import Cents

from tst.sim.automation.models import AreaDecision, AreaOwner, HeadcountTarget
from tst.sim.calendar import HISTORY_START_TURN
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
from tst.sim.modes.models import CompanyScore, GameMode, QuarterMark, Ranking, Venture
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
from tst.sim.robotics.models import (
    Depot,
    HumanoidSpec,
    PlantAutomation,
    RoboIncident,
    RoboticsWorld,
    Zone,
    ZoneMonth,
)
from tst.sim.space.models import SpaceState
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


@dataclass(frozen=True, slots=True)
class GameState:
    save_meta: SaveMeta
    turn: int  # the next turn to be played; 0 = January 2010
    companies: tuple[CompanyState, ...]  # sorted by id
    people: tuple[Person, ...] = ()  # sorted by id
    employments: tuple[Employment, ...] = ()  # sorted by id
    reveals: tuple[RevealState, ...] = ()  # sorted by (observer_company_id, person_id)
    searches: tuple[Search, ...] = ()  # open searches, sorted by id
    candidates: tuple[Candidate, ...] = ()  # open candidates, sorted by person id
    offers: tuple[Offer, ...] = ()  # pending offers, sorted by id
    person_states: tuple[PersonState, ...] = ()  # sorted by person id
    units: tuple[OrgUnit, ...] = ()  # active org units, sorted by id (M2)
    plans: tuple[HiringPlan, ...] = ()  # hiring plans that are not closed, sorted by id (M2)
    products: tuple[Product, ...] = ()  # products that are not retired, sorted by id (M3)
    product_segments: tuple[ProductSegment, ...] = ()  # sorted by (product_id, segment)
    markets: tuple[MarketSegment, ...] = ()  # sorted by (category, segment)
    cap_entries: tuple[CapEntry, ...] = ()  # sorted by id (M4)
    grants: tuple[OptionGrant, ...] = ()  # every option grant, sorted by id (M4)
    safes: tuple[Safe, ...] = ()  # every SAFE and bridge, sorted by id (M4)
    rounds: tuple[FundingRound, ...] = ()  # every priced round, sorted by id (M4)
    term_sheets: tuple[TermSheet, ...] = ()  # every term sheet, sorted by id (M4)
    seats: tuple[BoardSeat, ...] = ()  # board seats, sorted by id (M4)
    pools: tuple[WorkforcePool, ...] = ()  # rival workforce pools, by (company_id, function) (M5)
    rival_effects: tuple[RivalEffect, ...] = ()  # running effects, sorted by id (M5)
    rival_moves: tuple[RivalMove, ...] = ()  # the last 24 months of rival moves, by id (M5)
    approaches: tuple[PoachApproach, ...] = ()  # pending approaches, sorted by id (M5)
    segment_shares: tuple[SegmentShare, ...] = ()  # by (product_id, segment) (M5)
    free_agents: tuple[FreeAgent, ...] = ()  # available free agents, by person id (M6.0)
    relationships: tuple[Relationship, ...] = ()  # the player's pairs, by (a, b) (M6, 16.7)
    events: tuple[GameEvent, ...] = ()  # the last 24 months' events and any open, by id (M6)
    storylines: tuple[Storyline, ...] = ()  # active storylines, by id (M6, 16.6)
    queued: tuple[QueuedEvent, ...] = ()  # follow-ups not yet shown, by id (M6, 16.3)
    modifiers: tuple[Modifier, ...] = ()  # event modifiers still running, by id (M10b, 23.2)
    exec_seats: tuple[ExecSeat, ...] = ()  # seats ever filled, by (company_id, seat) (M8, 18.3)
    # M10c (24): authority by (company_id, seat); decisions of the last months and proposals
    authorities: tuple[Authority, ...] = ()
    exec_decisions: tuple[ExecDecision, ...] = ()
    proposals: tuple[Proposal, ...] = ()
    pitches: tuple[Pitch, ...] = ()  # M13b (27.1): pending and recent pitches, by id
    pitch_policies: tuple[PitchPolicy, ...] = ()  # M13b: by company_id
    # M27a (40): area owners by (company_id, area); the last months' area decisions by
    # (company_id, turn, seq). No owner row: the player manages the area.
    area_owners: tuple[AreaOwner, ...] = ()
    area_decisions: tuple[AreaDecision, ...] = ()
    headcount_targets: tuple[HeadcountTarget, ...] = ()  # M27b: Hiring's per-unit targets
    macro: MacroMonth | None = None  # the indicators phase 1 last set (M10, 20.1)
    loans: tuple[Loan, ...] = ()  # every loan, sorted by id (M10, 20.3)
    # M9 (19.2, 19.5): open offices by id; other regions' markets by (category, segment,
    # region); products' launches there by (product_id, region); their segments there by
    # (product_id, region, segment). The home region stays in markets and product_segments.
    offices: tuple[Office, ...] = ()
    regional_markets: tuple[RegionalMarket, ...] = ()
    product_regions: tuple[ProductRegion, ...] = ()
    # M10b (23.5): marketing budget split by region, by (product_id, region)
    marketing_splits: tuple[MarketingSplit, ...] = ()
    regional_segments: tuple[RegionalSegment, ...] = ()
    # M12a (22): facilities that are not closed, by id; each market good's latest month, in
    # components_history.yaml order (empty before phase 4 first runs); component contracts
    # active or settled in the last 24 months, by id; outages of the last 24 months, by id.
    facilities: tuple[Facility, ...] = ()
    supply: tuple[GoodMonth, ...] = ()
    contracts: tuple[SupplyContract, ...] = ()
    outages: tuple[Outage, ...] = ()
    # M11 (21): leads by (company_id, domain); projects (active, and stopped ones of the last
    # months) and licences by id; arrived eras by key.
    research_leads: tuple[ResearchLead, ...] = ()
    research_projects: tuple[ResearchProject, ...] = ()
    era_arrivals: tuple[EraArrival, ...] = ()
    era_windows: tuple[EraWindow, ...] = ()  # M13b (27.3): player first movers' windows
    licenses: tuple[License, ...] = ()
    # M12b (26.2, 26.3): contract-manufacturing and wafer contracts (active, and ended ones of
    # the last 24 months) by id; the last phase 5's production by product id.
    production_contracts: tuple[ProductionContract, ...] = ()
    production: tuple[ProductionMonth, ...] = ()
    # M13 (25): each company's IPO chain and its listed state, by company id; guidance by
    # (company_id, quarter_turn); month-end share prices of the last public.history_months, by
    # (company_id, turn); CEOs serving or ended lately, and their recent decisions, by id.
    listings: tuple[Listing, ...] = ()
    public_companies: tuple[PublicCompany, ...] = ()
    guidance: tuple[Guidance, ...] = ()
    share_months: tuple[ShareMonth, ...] = ()
    ceos: tuple[Ceo, ...] = ()
    ceo_decisions: tuple[CeoDecision, ...] = ()
    # M14 (28): listed rivals' sentiment by company id; what each acquirer knows of each
    # target by (acquirer_id, target_id); deals by id; closed acquisitions by deal id; acquired
    # key people during culture clash by person id.
    rival_listings: tuple[RivalListing, ...] = ()
    target_files: tuple[TargetFile, ...] = ()
    deals: tuple[Deal, ...] = ()
    acquisitions: tuple[Acquisition, ...] = ()
    acquired_people: tuple[AcquiredPerson, ...] = ()
    # M14b (29): press moments (pending, queued, or answered in the last 12 months) and every
    # promise, by id; credibility by company id; the player's feuds by (company_id, rival_id);
    # rival CEOs' statements of the last 24 months, by id.
    press_moments: tuple[PressMoment, ...] = ()
    promises: tuple[Promise, ...] = ()
    credibility: tuple[Credibility, ...] = ()
    feuds: tuple[Feud, ...] = ()
    statements: tuple[Statement, ...] = ()
    departures: tuple[Departure, ...] = ()  # resignations and poaches lately, by person id
    # M15b (30.1): company scores each December and at a game's end, oldest first
    scores: tuple[CompanyScore, ...] = ()
    mode: GameMode | None = None  # M15b (30.2-30.3): Sandbox or a scenario; None: a campaign
    rankings: tuple[Ranking, ...] = ()  # M15b (30.4): every January's lists, oldest first
    quarter_marks: tuple[QuarterMark, ...] = ()  # M15b: products at the last reports, by id
    ventures: tuple[Venture, ...] = ()  # M15b addendum 10: the player's sold companies
    # M24 (32): founders' lives by person id; every personal-book entry, oldest first (never
    # in a company's books); foundations by person id; influence by (company_id, region).
    founder_lives: tuple[FounderLife, ...] = ()
    personal_book: tuple[PersonalEntry, ...] = ()
    foundations: tuple[Foundation, ...] = ()
    influence: tuple[Influence, ...] = ()
    # M26 (37): startups' rounds, the founder's angel stakes and trades (each by id), public
    # holdings by (person_id, company_id), family offices by person id, net worth at each
    # month end and the market index (oldest first, the last family_office.index_months).
    startup_rounds: tuple[StartupRound, ...] = ()
    angel_stakes: tuple[AngelStake, ...] = ()
    public_holdings: tuple[PublicHolding, ...] = ()
    personal_trades: tuple[PersonalTrade, ...] = ()
    family_offices: tuple[FamilyOffice, ...] = ()
    wealth_points: tuple[WealthPoint, ...] = ()
    market_index: tuple[IndexPoint, ...] = ()
    network: tuple[NetworkEntry, ...] = ()  # by person id
    # M16 (31.1): every holding of one company by another, open or ended, sorted by id
    ownerships: tuple[Ownership, ...] = ()
    holdings: tuple[Holding, ...] = ()  # M16 (31.2): the player's holding company, if formed
    stakes: tuple[Stake, ...] = ()  # M16 (31.3, 31.5): stakes the group does not control, by id
    mandates: tuple[Mandate, ...] = ()  # M16 (31.4): subsidiaries' mandates, by company id
    group_pitches: tuple[GroupPitch, ...] = ()  # M16 (31.4): subsidiary CEOs' requests, by id
    group_listings: tuple[GroupListing, ...] = ()  # M16 (31.5): carve-outs and spin-offs
    personal_stakes: tuple[PersonalStake, ...] = ()  # M16 (31.5): the founder's own shares
    transfer_flows: tuple[TransferFlow, ...] = ()  # M16 (31.6): intra-group supply, by id
    commodity_deals: tuple[CommodityDeal, ...] = ()  # M17 (33.3): contracts and offtakes, by id
    # M18 (34): every block's hidden truth, by (region order, index) (empty in saves made
    # before M18 and in hand-built states: nothing to explore); suppliers' licences; desk
    # studies, projects and drill holes by id ((project_id, n) for holes).
    geo_blocks: tuple[GeoBlock, ...] = ()
    supplier_licences: tuple[SupplierLicence, ...] = ()
    desk_studies: tuple[DeskStudy, ...] = ()
    projects: tuple[Project, ...] = ()
    holes: tuple[Hole, ...] = ()
    # M20 (36): refineries' own state by facility id, refinery contracts by id, and this
    # month's own-group supply (replaced each phase 4).
    refineries: tuple[Refinery, ...] = ()
    refining_deals: tuple[RefiningDeal, ...] = ()
    own_supply: tuple[OwnSupply, ...] = ()
    # M21 (38.2): fabs' own state by facility id
    fabs: tuple[Fab, ...] = ()
    # M23a: counterparties' memory of broken contracts, and fabs' foundry contracts by id
    relations: tuple[Relation, ...] = ()
    foundry_contracts: tuple[FoundryContract, ...] = ()
    # M19 (35): mines by facility id (closed ones too, until reclaimed and after), the deals
    # they sign as sellers by id, and rivals' bids for the group's projects and mines by id
    mines: tuple[Mine, ...] = ()
    mine_deals: tuple[MineDeal, ...] = ()
    rival_bids: tuple[RivalBid, ...] = ()
    # M22 (39): seeded tension months after 2025 by turn; seeded rules and suspensions in the
    # order they arrived; licences by id; compliant variants by product id; entity listings in
    # listing order; sites by (kind, id); blocked customers leaving by (product, region,
    # segment); notices behind geopolitical events, by (turn, company, template)
    tension: tuple[TensionMonth, ...] = ()
    seeded_rules: tuple[SeededRule, ...] = ()
    suspensions: tuple[Suspension, ...] = ()
    licences: tuple[Licence, ...] = ()
    variants: tuple[Variant, ...] = ()
    entity_listings: tuple[EntityListing, ...] = ()
    sites: tuple[Site, ...] = ()
    exits: tuple[Exit, ...] = ()
    geo_notices: tuple[Notice, ...] = ()
    # M28 (41): the living world from January 2026: chain companies by company id, their
    # facilities by id, each good's last world month by good, regions' cycles by region, World
    # news by id (the last world.news_months), rival-on-rival deals by id, rival owners'
    # mandates by company id, rivals' offtakes by id, bids for the player by id, Chinese
    # foundries' lags by foundry. All empty before 2026.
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
    # M36 (45): the player's family (None: Family set to none) and its members by person id
    family: Family | None = None
    family_members: tuple[FamilyMember, ...] = ()
    # M31 (44): platforms by id, their regions by (platform, region), device lines' platforms
    # by product, listings by (product, platform, region), gatekeepers' reviews (a year),
    # open-sourced products by product, standards contests by id and products' formats. Empty
    # until the first platforms month materialises the historical platforms.
    platforms: tuple[Platform, ...] = ()
    platform_regions: tuple[PlatformRegion, ...] = ()
    device_runs: tuple[DeviceRun, ...] = ()
    platform_listings: tuple[PlatformListing, ...] = ()
    platform_reviews: tuple[Review, ...] = ()
    open_sources: tuple[OpenSource, ...] = ()
    standards: tuple[Standard, ...] = ()
    product_standards: tuple[ProductStandard, ...] = ()
    steering_products: tuple[int, ...] = ()  # the player's apps that link to pay outside (44.5)
    rival_stores: tuple[RivalStore, ...] = ()  # alternative stores where the law allows (44.8)
    # M32 (46): owned plants by facility id, PPAs and grid-queue entries by id, companies'
    # monthly power books by (company, region, turn) for power.history_months, grid outages
    # that happened (the same window), regions' seeded paths after 2025 (this year's), and the
    # game-wide draws. Empty until a company signs, builds or meters anything.
    plants: tuple[Plant, ...] = ()
    ppas: tuple[Ppa, ...] = ()
    grid_queue: tuple[QueueEntry, ...] = ()
    power_months: tuple[PowerMonth, ...] = ()
    grid_outages: tuple[GridOutage, ...] = ()
    region_paths: tuple[RegionPath, ...] = ()
    power_world: PowerWorld = field(default_factory=PowerWorld)
    # M34 (48): designations from the model (history's are regulation.yaml's), year-ahead
    # warnings, duties, investigations, structural warning signs and orders. Ids are max + 1.
    designations: tuple[Designation, ...] = ()
    designation_warnings: tuple[DesignationWarning, ...] = ()
    duties: tuple[Duty, ...] = ()
    reg_cases: tuple[Case, ...] = ()
    reg_watches: tuple[Watch, ...] = ()
    reg_orders: tuple[Order, ...] = ()
    # (company id, its booked revenue in each of the last 12 months, oldest first), from 2026
    reg_turnover: tuple[tuple[int, tuple[int, ...]], ...] = ()
    # M33 (47): ASML's queue (orders by id, open and recent), deliveries (the last
    # equipment.queue.history_years), each generation's capacity a year from equipment.start,
    # companies' tools not yet in a fab, the lithography programme's stages, the player's own
    # tool lines and which tools each fab runs on. Rivals' orders run from turn 0.
    tool_orders: tuple[ToolOrder, ...] = ()
    tool_deliveries: tuple[Delivery, ...] = ()
    supplier_years: tuple[SupplierYear, ...] = ()
    tool_stock: tuple[ToolStock, ...] = ()
    programmes: tuple[Programme, ...] = ()
    own_tools: tuple[OwnTools, ...] = ()
    fab_tools: tuple[FabTools, ...] = ()
    # M38 (49): cars' designs by product id, the player's cell plants and charging networks by
    # facility id, this month's own-cell lots, product months (vehicles.history_months),
    # incidents that happened, and the game-wide EV paths, approvals and suspensions.
    vehicle_specs: tuple[VehicleSpec, ...] = ()
    cell_plants: tuple[CellPlant, ...] = ()
    charging_networks: tuple[ChargingNetwork, ...] = ()
    cell_lots: tuple[CellLot, ...] = ()
    vehicle_months: tuple[VehicleMonth, ...] = ()
    incidents: tuple[Incident, ...] = ()
    vehicle_world: VehicleWorld = field(default_factory=VehicleWorld)
    # M41 (50): medical products' designs, submissions and clearances, studies, coverage and
    # clinicians' adoption, plants' quality systems, inspections, recalls and regulators' review
    # drift after 2025. Empty for a company without medical devices.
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
    # M37 (52.3-52.4): rival leaders' successions, deaths and relaunched brands from January
    # 2040; None in every game before then (52.5 target 1)
    dynasty: DynastyState | None = None
    # M39 (53): robots in the player's plants by facility id, humanoid designs by product id,
    # robotaxi zones and depots, zone months (robotics.history_months), incidents that happened,
    # and the game-wide installations' growth, humanoid adoption and rival operators' cities.
    plant_automations: tuple[PlantAutomation, ...] = ()
    humanoid_specs: tuple[HumanoidSpec, ...] = ()
    zones: tuple[Zone, ...] = ()
    depots: tuple[Depot, ...] = ()
    zone_months: tuple[ZoneMonth, ...] = ()
    robo_incidents: tuple[RoboIncident, ...] = ()
    robotics_world: RoboticsWorld = field(default_factory=RoboticsWorld)
    # M42 (55): pharmaceutical programmes (each molecule's hidden efficacy and safety inside,
    # never shown), readouts, reviews and authorisations, marketed drugs, HTAs, drug months
    # (pharma.history_months), rivals' seeded approvals, seeded rules and IRA picks, plants,
    # contract supply, inspections, recalls, assets listed for licence and deals. Empty for a game
    # where no company has entered pharmaceuticals (55.6 target 1).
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
    pharma_markets: tuple[pharma.MarketLevel, ...] = ()  # M43a's ceilings from 2026
    # M40 (56): launch vehicle designs, constellations, licences, launches flown, constellation
    # months and the game-wide space world (rivals' growth and the debris rule, both hidden)
    space: SpaceState = field(default_factory=SpaceState)
    # M53 (62): the player's networks, spectrum licences, auctions (announced and run), line
    # settings, network months and the game-wide telecom world (6G's month, growth, seeded
    # auctions and bans, hidden until they come)
    telecom: TelecomState = field(default_factory=TelecomState)
    # M54 (64.4, ADR-0025): translation marks, currency forwards, hedging programmes, the indexes'
    # seeded walk after 2025 (drawn month by month as they come) and translation months
    fx: FxState = field(default_factory=FxState)
    # M54 (64.1-64.3): the player's banks (balance sheets in integer cents), payments networks,
    # insurers, their months, and the game-wide draws (growth after 2025, catastrophes that came)
    finserv: FinservState = field(default_factory=FinservState)
    # M55 (65): titles (content assets), creative leads and leads on offer, line settings,
    # licences, divest-or-ban laws, service months, the ad market's months and the game-wide
    # draws (growth, eras, generations, strikes; hidden until they come)
    media: MediaState = field(default_factory=MediaState)
    # M44 (57): tenders (seeded and named, hidden until announced), the player's bids, protests,
    # government contracts, staff and facility clearances, controlled (ITAR-style) products,
    # each company's defence record, and the game-wide budgets' seeded growth and id counters.
    tenders: tuple[Tender, ...] = ()
    gov_bids: tuple[Bid, ...] = ()
    protests: tuple[Protest, ...] = ()
    gov_contracts: tuple[Contract, ...] = ()
    clearances: tuple[GovClearance, ...] = ()
    facility_clearances: tuple[FacilityClearance, ...] = ()
    controlled_products: tuple[ControlledProduct, ...] = ()
    defence_records: tuple[DefenceRecord, ...] = ()
    government_world: GovernmentWorld = field(default_factory=GovernmentWorld)
    next_ids: NextIds = field(default_factory=NextIds)
    # M30: values derived from this state (indexes, groups), computed once each. Not part of
    # the state: never compared, saved or passed on by `replace` (a new state starts empty).
    _memo: dict[object, Any] = field(
        default_factory=dict, init=False, repr=False, compare=False, hash=False
    )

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


_STATE_INIT: Final = tuple(f.name for f in dataclasses.fields(GameState) if f.init)
_STATE_FIELDS: Final = frozenset(_STATE_INIT)
_GET_STATE: Final = attrgetter(*_STATE_INIT)  # every init field at once, in C
_SET_STATE: Final = tuple(GameState.__dict__[n].__set__ for n in _STATE_INIT)  # slot setters
_SET_MEMO: Final = GameState.__dict__["_memo"].__set__


def _copy_state(state: GameState, changes: dict[str, Any]) -> GameState:
    """`dataclasses.replace` for a GameState, ~3x faster (M36p: ~700 state replaces a month in
    2039): the same new object (every init field copied, `changes` set, a fresh `_memo`),
    without building the keyword arguments of a 160-field __init__. GameState has no
    __post_init__, so there is nothing else __init__ would do."""
    new = object.__new__(GameState)
    for set_field, value in zip(_SET_STATE, _GET_STATE(state), strict=True):
        set_field(new, value)
    for name, value in changes.items():
        object.__setattr__(new, name, value)
    _SET_MEMO(new, {})
    return new


def replace[D](obj: D, /, **changes: Any) -> D:
    """`dataclasses.replace`, with a fast path for GameState (`_copy_state`); any other
    object, or a change that is not a GameState init field, goes to dataclasses (which
    raises as it always did)."""
    if type(obj) is GameState and changes.keys() <= _STATE_FIELDS:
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
