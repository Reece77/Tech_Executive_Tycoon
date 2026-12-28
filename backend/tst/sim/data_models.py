"""Pydantic schemas for balance and seed data (ADR-0008).

Model definitions only: this module never reads files. `tst.loader` parses the YAML and
validates it with these models. Unknown keys and out-of-range values fail validation.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from simcore.kernel.money import BP_DENOMINATOR

from tst.sim.calendar import (
    MONTHS_PER_YEAR,
    START_2008,
    START_YEARS,
    TURN_ZERO,
    turn_to_ym,
    ym_to_turn,
)
from tst.sim.chips.config import ChipsBalance
from tst.sim.commodities.config import (
    CommoditiesFile,
    CommoditiesHistoryFile,
    CommodityBalance,
    OfftakeBalance,
    PowerBalance,
    PowerHistoryFile,
    SuppliersFile,
)
from tst.sim.contracts.config import ContractsBalance
from tst.sim.dynasty.config import DynastyBalance
from tst.sim.equipment.config import EquipmentBalance, EquipmentFile
from tst.sim.events.data import (
    EFFECT_TYPES,
    LOAN_EFFECTS,
    SEVERITIES,
    TRIGGERS,
    VALUELESS,
    EventTemplate,
)
from tst.sim.exploration.config import ExplorationBalance, GeologyBalance, GeologyFile
from tst.sim.fabs.config import FabBalance, NodesFile
from tst.sim.facilities.config import (
    ComponentsHistoryFile,
    ComputeBalance,
    FacilityBalance,
    SupplyBalance,
)
from tst.sim.family.config import EstateRegion, FamilyBalance
from tst.sim.finance.board_config import BoardRoomBalance
from tst.sim.finserv.config import FinservBalance, FinservFile
from tst.sim.founder.config import (
    AngelBalance,
    FamilyOfficeBalance,
    FoundationBalance,
    InfluenceBalance,
    PersonaBalance,
    PersonalBalance,
    StressBalance,
)
from tst.sim.fx.config import FxBalance, FxFile
from tst.sim.geopolitics.config import (
    CountriesFile,
    ExportControlsFile,
    GeopoliticsBalance,
    PlacesFile,
    TariffsFile,
)
from tst.sim.government.config import GovernmentBalance, GovernmentFile
from tst.sim.group.config import GroupBalance
from tst.sim.group.conglomerate_config import ConglomerateBalance
from tst.sim.hardware.config import HardwareBalance
from tst.sim.markets_public.config import Bank, CeoBalance, IpoBalance, PublicBalance
from tst.sim.media.config import MediaBalance, MediaFile
from tst.sim.medical.config import MedicalBalance, MedicalFile
from tst.sim.meetings.config import MeetingsBalance
from tst.sim.mining.config import MiningBalance, NationalizationHistory
from tst.sim.mna.data import AntitrustBalance, IntegrationBalance, MnaBalance
from tst.sim.modes.config import (
    ChallengesBalance,
    HistoricalScenario,
    RankBalance,
    SandboxBalance,
    ScoreBalance,
    SerialBalance,
    StoryBalance,
)
from tst.sim.modes.custom_config import EditorBalance
from tst.sim.modes.tutorial_config import (
    TUTORIAL_PREFIX,
    TutorialAchievement,
    TutorialChapter,
)
from tst.sim.negotiation.config import LlmBalance, NegotiationBalance
from tst.sim.org.voice_data import Voice
from tst.sim.people.careers_config import (
    CareersBalance,
    ChemistryBalance,
    MentoringBalance,
    NoncompeteFile,
    PromisesBalance,
)
from tst.sim.pharma.config import PharmaBalance, PharmaFile
from tst.sim.platforms.config import PlatformsBalance, PlatformsFile
from tst.sim.power.config import PowerFile
from tst.sim.press.config import (
    FeudBalance,
    PressBalance,
    PromiseBalance,
    RecruitBalance,
)
from tst.sim.refining.config import RefiningBalance
from tst.sim.regulation.config import RegulationBalance, RegulationFile
from tst.sim.research.data import ErasFile, RndBalance, TechFrontierFile, latest_year
from tst.sim.rivals.strategy.config import RelationsBalance, RivalsFile, StrategyBalance
from tst.sim.robotics.config import RoboticsBalance, RoboticsFile
from tst.sim.scaleview.config import ScaleviewBalance
from tst.sim.space.config import SpaceBalance, SpaceFile
from tst.sim.talent.config import TalentBalance, UniversitiesFile
from tst.sim.talks.config import TalksBalance
from tst.sim.telecom.config import TelecomBalance, TelecomFile
from tst.sim.vehicles.config import VehiclesBalance, VehiclesFile
from tst.sim.world.config import ChainCompaniesFile, WorldBalance

SCORE_MAX = 100  # quality, feature score, brand and appeal are on 0-100 (formulas.md 11.6)


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


# ---------------------------------------------------------------------------
# balance.yaml
# ---------------------------------------------------------------------------


class CompanyBalance(_Frozen):
    base_monthly_cost_cents: int = Field(ge=0)


class CostsBalance(_Frozen):
    tools_per_head_cents: int = Field(ge=0)  # M4c: software, equipment and travel per head


class ScenarioBalance(_Frozen):
    starting_cash_cents: int = Field(ge=0)


class DifficultyBalance(_Frozen):
    starting_cash_mult_bp: int = Field(gt=0)


class BackupBalance(_Frozen):
    every_n_turns: int = Field(gt=0)
    keep_periodic: int = Field(gt=0)


class RetentionBalance(_Frozen):
    """Old history rows summarised, not lost (M30; tst.db.history)."""

    snapshot_months: int = Field(gt=0)
    log_months: int = Field(gt=0)
    major_news: tuple[str, ...]
    # M45: months after a candidate closed before the records nothing reads leave the save
    candidate_people_months: int = Field(gt=0)


class InboxBalance(_Frozen):
    """The inbox (formulas.md 23.1, M10b)."""

    auto_archive_months: int = Field(gt=0)


class HolidayBalance(_Frozen):
    """Auto-advance (formulas.md 17.1)."""

    max_months: int = Field(gt=0)
    default_months: int = Field(gt=0)
    default_stop: Literal["minor", "major", "critical"]
    stop_runway_months: int = Field(ge=0)
    # M71 (sub-task 2): what Until needed and Holiday stop for, and What next warns of
    idle_months: int = Field(ge=1)
    cash_months: int = Field(ge=1)
    capital_margin: float = Field(ge=0.0, le=0.1)  # tunable-exempt: validation bound, 10 points
    headcount_fall: float = Field(gt=0.0, lt=1.0)

    @model_validator(mode="after")
    def _check(self) -> HolidayBalance:
        if self.default_months > self.max_months:
            raise ValueError("holiday.default_months must not exceed holiday.max_months")
        return self


class CooBalance(_Frozen):
    """Ask my COO (formulas.md 17.3)."""

    max_question_chars: int = Field(gt=0)
    max_answer_words: int = Field(gt=0)
    keep_answers: int = Field(gt=0)
    max_issues: int = Field(gt=0)
    runway_months: int = Field(ge=0)
    morale_below: float = Field(ge=0)
    role_open_months: int = Field(ge=0)
    board_below: float = Field(ge=0)


DIFFICULTY_LEVELS = ("easy", "standard", "hard", "ironman")  # ADR-0011
DEFAULT_DIFFICULTY = "standard"
LEVELS = ("junior", "mid", "senior", "staff", "principal", "exec")  # formulas.md section 2


class Span(_Frozen):
    """An inclusive [min, max] pair, written in YAML as a two-item list."""

    lo: float
    hi: float

    @model_validator(mode="before")
    @classmethod
    def _from_list(cls, value: object) -> object:
        if isinstance(value, list | tuple):
            if len(value) != 2:
                raise ValueError("expected [min, max]")
            return {"lo": value[0], "hi": value[-1]}
        return value

    @model_validator(mode="after")
    def _ordered(self) -> Span:
        if self.lo > self.hi:
            raise ValueError(f"min {self.lo} is greater than max {self.hi}")
        return self


class AgeBand(_Frozen):
    from_age: int = Field(ge=0)
    value: float


def _check_bands(bands: tuple[AgeBand, ...], name: str) -> None:
    if not bands or bands[0].from_age != 0:
        raise ValueError(f"{name}: the first band must start at from_age 0")
    ages = [b.from_age for b in bands]
    if ages != sorted(set(ages)):
        raise ValueError(f"{name}: from_age values must be strictly increasing")


def band_value(bands: tuple[AgeBand, ...], age: int) -> float:
    """Value of the last band whose from_age <= age."""
    value = bands[0].value
    for band in bands:
        if age >= band.from_age:
            value = band.value
    return value


class LevelCA(_Frozen):
    mean: float
    sd: float = Field(ge=0)


class SkillNoise(_Frozen):
    primary: float = Field(ge=0)
    secondary: float = Field(ge=0)


class PeopleBalance(_Frozen):
    level_ca: dict[str, LevelCA]
    level_age: dict[str, Span]
    ca_clip: Span
    skill_noise_sd: SkillNoise
    secondary_offset: float
    other_skill_range: Span
    ca_tolerance: float = Field(gt=0)
    pa_gap_mean: tuple[AgeBand, ...]
    pa_gap_sd: float = Field(ge=0)
    personality_mean: float
    personality_sd: float = Field(ge=0)
    interest_count: Span
    max_tags: int = Field(ge=0)
    region_weights: dict[str, float]
    retire_bp_per_year_over_60: int = Field(ge=0)
    retire_from_age: int = Field(gt=0)
    # M15b (playtest 3 addendum 13): after this many months in the player's company these
    # attributes show exactly (leadership fit becomes a single star value)
    reveal_tenure_months: int = Field(default=12, ge=1)
    reveal_tenure_attributes: tuple[str, ...] = ("leadership", "mentoring", "communication")

    @model_validator(mode="after")
    def _check(self) -> PeopleBalance:
        for name, table in (("level_ca", self.level_ca), ("level_age", self.level_age)):
            if sorted(table) != sorted(LEVELS):
                raise ValueError(f"{name} must define exactly {list(LEVELS)}")
        _check_bands(self.pa_gap_mean, "pa_gap_mean")
        if any(w < 0 for w in self.region_weights.values()) or not any(
            w > 0 for w in self.region_weights.values()
        ):
            raise ValueError("region_weights must be non-negative with at least one positive")
        return self


class PayrollBalance(_Frozen):
    salary_round_to_cents: int = Field(gt=0)
    benefits_bp: int = Field(ge=0)
    office_cost_per_head_cents: int = Field(ge=0)
    severance_months: int = Field(ge=0)


class GrowthBalance(_Frozen):
    rate: float = Field(ge=0)
    age_factor: tuple[AgeBand, ...]
    decline: tuple[AgeBand, ...]
    noise_rel_sd: float = Field(ge=0)

    @model_validator(mode="after")
    def _check(self) -> GrowthBalance:
        _check_bands(self.age_factor, "age_factor")
        _check_bands(self.decline, "decline")
        return self


REVEAL_ACTIONS = (
    "job_post_screen",
    "network_intro",
    "interview",
    "reference_check",
    "scouting_month",
    "employed_month",
    "public_appearance",  # M15b: a rival CEO's public statement or feud (addendum 11)
    "rival_approach",  # M15b: a poach search opened on the CEO's company
    "rival_diligence",  # M15b: diligence done on the CEO's company
)


class InitialHalfWidth(_Frozen):
    skill: float = Field(ge=0)
    personality: float = Field(ge=0)
    pa: float = Field(ge=0)


class RevealBalance(_Frozen):
    initial_hw: InitialHalfWidth
    strength: dict[str, float]
    scout_base: float
    scout_divisor: float = Field(gt=0)
    pa_scout_divisor: float = Field(gt=0)
    founder_pa_hw: float = Field(ge=0)
    pa_scout_clamp: Span
    pa_strength: dict[str, float]
    pa_phrase_bounds: tuple[float, ...]

    @model_validator(mode="after")
    def _check(self) -> RevealBalance:
        for name, table in (("strength", self.strength), ("pa_strength", self.pa_strength)):
            if sorted(table) != sorted(REVEAL_ACTIONS):
                raise ValueError(f"{name} must define exactly {list(REVEAL_ACTIONS)}")
            if any(not 0 <= s <= 1 for s in table.values()):
                raise ValueError(f"{name} values must be fractions in [0, 1]")
        if list(self.pa_phrase_bounds) != sorted(self.pa_phrase_bounds):
            raise ValueError("pa_phrase_bounds must be increasing")
        return self


class FounderBalance(_Frozen):
    skill_base: float
    skill_points: int = Field(ge=0)
    skill_cap: float
    default_age: int
    age_range: Span
    default_region: str
    energy_per_month: int = Field(ge=0)
    energy_cost: dict[str, int]

    @model_validator(mode="after")
    def _check(self) -> FounderBalance:
        if not self.age_range.lo <= self.default_age <= self.age_range.hi:
            raise ValueError("default_age must be within age_range")
        if self.skill_base > self.skill_cap:
            raise ValueError("skill_base must not exceed skill_cap")
        if sorted(self.energy_cost) != sorted(ENERGY_ACTIONS):
            raise ValueError(f"energy_cost must define exactly {list(ENERGY_ACTIONS)}")
        return self


ENERGY_ACTIONS = (
    "interview",
    "reference_check",
    "job_post",
    "recruiter",
    "network",
    "offer",
    # M2 org actions (formulas.md section 6)
    "create_unit",
    "dissolve_unit",
    "move_unit",
    "set_leader",
    "move_person",
    "set_policy",
    "give_raise",
    "promote",
    "hiring_plan",
    # M3 product actions and founder scouting (formulas.md sections 6, 11)
    "scout_search",
    "create_product",
    "assign_unit",
    "unassign_unit",
    "set_price",
    "set_marketing",
    "add_segment",
    "launch_product",
    "sunset_product",
    "cancel_product",
    # M4 finance (formulas.md sections 6, 14)
    "raise_safe",
    "start_round",
    "accept_term_sheet",
    "accept_bridge",
    "name_nominee",
    # M5 rivals (formulas.md 15.6)
    "poach_search",
    "choose_event",  # M6 (formulas.md 16.3): energy 0
    "appoint_executive",  # M8 (formulas.md 18.3)
    "remove_executive",  # M8 (18.3)
    "set_product_division",  # M8 (18.1)
    "set_shared_services",  # M8 (18.4)
    "assign_mentor",  # M63 (68.4)
    "end_mentoring",  # M63 (68.4)
)
CHANNELS = ("network", "job_post", "recruiter")  # formulas.md section 7
HIRING_LEVELS = ("junior", "mid", "senior", "staff")


class ChannelBalance(_Frozen):
    size: Span
    sociability_bonus: int = Field(ge=0)
    sociability_threshold: float = Field(ge=0)
    level_mix: dict[str, float]
    knowledge: tuple[str, ...]

    @model_validator(mode="after")
    def _check(self) -> ChannelBalance:
        unknown = sorted(set(self.level_mix) - set(LEVELS))
        if unknown:
            raise ValueError(f"level_mix has unknown levels {unknown}")
        if any(w < 0 for w in self.level_mix.values()) or not any(
            w > 0 for w in self.level_mix.values()
        ):
            raise ValueError("level_mix needs non-negative weights with one positive")
        bad = sorted(set(self.knowledge) - set(REVEAL_ACTIONS))
        if bad:
            raise ValueError(f"knowledge has unknown actions {bad}")
        return self


class OfferBalance(_Frozen):
    w_salary: float
    w_equity: float
    w_fit: float
    w_risk: float
    ambition_equity_boost: float
    ambition_boost_above: float
    equity_value_per_bp: float
    stage_appeal: dict[int, float]
    stage_equity_mult: dict[int, float]
    k: float
    threshold: float


class HiringBalance(_Frozen):
    hint_bands: Span
    channel: dict[str, ChannelBalance]
    job_post_cost_cents: int = Field(ge=0)
    recruiter_fee_bp: int = Field(ge=0)
    emergency_base_salaries: float = Field(gt=0)  # M71r-A (review 12 item 10)
    candidate_shelf_turns: int = Field(gt=0)
    lowball_ratio: float = Field(ge=0)
    max_offer_equity_bp: int = Field(ge=0)
    relocation_cents: int = Field(default=0, ge=0)  # M9 (19.3): a relocating hire's fee
    pitch_per_recruiting: float
    pitch_neutral: float
    offer: OfferBalance

    @model_validator(mode="after")
    def _check(self) -> HiringBalance:
        if sorted(self.channel) != sorted(CHANNELS):
            raise ValueError(f"channel must define exactly {list(CHANNELS)}")
        return self


class MoraleBalance(_Frozen):
    new_hire: float
    target_base: float
    pay_slope: float
    pay_min: float
    pay_max: float
    fit_per_interest: float
    work_style_mismatch: float
    runway_warn_months: float
    runway_crit_months: float
    runway_warn: float
    runway_crit: float
    workload_term: float
    rate: float = Field(ge=0, le=1)
    noise_scale: float = Field(ge=0)
    fire_penalty: float
    fire_penalty_culture_carrier: float


class ResignBalance(_Frozen):
    base_bp: float = Field(ge=0)
    cap_bp: float = Field(ge=0)
    morale_floor: float
    morale_divisor: float = Field(gt=0)
    loyalty_divisor: float = Field(gt=0)
    job_hopper_mult: float = Field(ge=0)


class TagsBalance(_Frozen):
    reveal_bp_per_month: int = Field(ge=0)
    reveal_bp_on_check: int = Field(ge=0)


# Teammate tags with a morale term (formulas.md 13.6). From M6 credit_taker and
# toxic_high_performer act through relationships instead (16.7).
ORG_TAGS = ("culture_carrier",)
MENTOR_TAG = "mentor"  # formulas.md 13.5


class ReorgBalance(_Frozen):
    move: float
    new_leader_members: float
    replaced_leader: float
    dissolve_members: float


class RemoteBalance(_Frozen):
    sociable_at: float
    sociable_morale: float
    solitary_at: float
    solitary_morale: float


class OrgBalance(_Frozen):
    department_unlock_headcount: int = Field(ge=0)
    span_base: int = Field(ge=1)
    span_per_leadership: float = Field(gt=0)
    manager_morale_slope: float
    manager_morale_cap: float = Field(ge=0)
    manager_label_bands: Span
    mentoring_neutral: float
    mentoring_divisor: float = Field(gt=0)
    mentor_tag_bonus: float
    growth_mult_min: float = Field(ge=0)
    growth_mult_max: float = Field(ge=0)
    tag_morale: dict[str, float]
    tag_morale_cap: dict[str, float]
    reorg: ReorgBalance
    raise_morale: float
    raise_threshold_bp: int = Field(ge=0)
    raise_cooldown_turns: int = Field(ge=0)
    pay_cut_morale: float
    promote_morale: float
    promote_raise: float = Field(ge=0)  # M71r-A: Promote and raise's proposal over current pay
    remote: RemoteBalance
    # M8 (formulas.md 18.1-18.4): divisions, coordination cost and support
    division_stage: int = Field(ge=0)
    max_divisions: int = Field(ge=0)
    layer_tax: float = Field(ge=0)
    layer_floor: float = Field(ge=0, le=1)
    layer_free_depth: int = Field(ge=0)
    cross_division_factor: float = Field(gt=0, le=1)
    support_ratio: float = Field(gt=0)
    support_shortfall: float = Field(ge=0, le=1)
    support_morale: float
    embedded_bonus: float = Field(gt=0)
    support_churn: float = Field(ge=0)  # churn x (1 + support_churn (1 - c) k_COO) (18.4)

    @model_validator(mode="after")
    def _check(self) -> OrgBalance:
        if self.growth_mult_min > self.growth_mult_max:
            raise ValueError("growth_mult_min must not exceed growth_mult_max")
        for name, table in (
            ("tag_morale", self.tag_morale),
            ("tag_morale_cap", self.tag_morale_cap),
        ):
            if sorted(table) != sorted(ORG_TAGS):
                raise ValueError(f"{name} must define exactly {list(ORG_TAGS)}")
        for tag in ORG_TAGS:
            effect, cap = self.tag_morale[tag], self.tag_morale_cap[tag]
            if effect * cap < 0:
                raise ValueError(
                    f"tag_morale_cap.{tag} must have the same sign as tag_morale.{tag}"
                )
        return self


class SeatDef(_Frozen):
    """One executive seat (formulas.md 18.3): skill weights of the seat score s and the
    coefficient of its effect."""

    label: str = Field(min_length=1)
    weights: dict[str, float]
    effect: float = Field(ge=0)
    confidence: float = Field(default=0.0, ge=0)  # CFO: director confidence a month per e
    # M8 redesign (Reece, 2026-10-31): effects that still matter at a plateau (18.3)
    qcap: float = Field(default=0.0, ge=0)  # CTO: Q_cap x (1 + qcap e)
    churn: float = Field(default=0.0, ge=0)  # CPO: base churn x (1 - churn e)
    brand: float = Field(default=0.0, ge=0)  # CMO: B* x (1 + brand e), at most 100
    awareness: float = Field(default=0.0, ge=0)  # CMO: awareness x (1 + awareness e)
    pricing: float = Field(default=0.0, ge=0)  # CRO: p_ref x (1 + pricing e) in sales segments

    @model_validator(mode="after")
    def _check(self) -> SeatDef:
        if any(w < 0 for w in self.weights.values()) or not _sums_to_one(self.weights.values()):
            raise ValueError("exec seat weights must be >= 0 and sum to 1")
        return self


class ExecSeatsBalance(_Frozen):
    stage: int = Field(ge=0)
    min_level: str
    score_mid: float
    score_span: float = Field(gt=0)
    effect_min: float
    effect_max: float
    vacant_effect: float
    appoint_morale: float
    remove_morale: float
    fit_bands: Span  # displayed seat score: below lo "weak", from hi "strong", else "fair"
    seats: dict[str, SeatDef] = Field(min_length=1)

    @model_validator(mode="after")
    def _check(self) -> ExecSeatsBalance:
        if self.min_level not in LEVELS:
            raise ValueError(f"exec_seats.min_level must be one of {list(LEVELS)}")
        if self.effect_min > self.effect_max:
            raise ValueError("exec_seats.effect_min exceeds effect_max")
        return self


class DelegatesBalance(_Frozen):
    energy_per_month: int = Field(ge=0)
    scout_cost: int = Field(ge=0)
    max_ratio_bp: int = Field(gt=0)


# --- Products and markets (M3, formulas.md section 11) -------------------------------------

PRODUCT_TAGS = ("quiet_genius", "toxic_high_performer", "perfectionist", "maverick")  # 11.10


class TagOutput(_Frozen):
    output: float = Field(gt=0)


class ProductsBalance(_Frozen):
    start_quality: float = Field(ge=0, le=100)
    launch_min_quality: float = Field(ge=0, le=100)
    launch_min_feature: float = Field(ge=0, le=100)
    morale_factor_base: float = Field(ge=0)
    morale_factor_slope: float
    coord_free_builders: int = Field(ge=0)
    coord_per_builder: float = Field(ge=0)
    coord_floor: float = Field(ge=0, le=1)
    dev_noise_sd: float = Field(ge=0)
    maverick_noise_sd: float = Field(ge=0)
    dev_noise_sd_cap: float = Field(ge=0)
    seller_rate: dict[str, float]
    marketer_mk: float = Field(ge=0)
    marketer_lift: float = Field(ge=0)
    marketer_lift_cap: float = Field(ge=0)
    marketer_lift_from_mk: float = Field(ge=0)
    budget_mk_unit_cents: int = Field(gt=0)
    qcap_per_skill: float = Field(gt=0)
    quality_rate: float = Field(ge=0, le=1)
    overcap_decay: float = Field(ge=0, le=1)
    rot_threshold: float = Field(ge=0)
    rot_per_month: float = Field(ge=0)
    brand_rate: float = Field(ge=0, le=1)
    tag: dict[str, TagOutput]
    perfectionist_qcap_bonus: float = Field(ge=0)
    pace_bands: Span
    arr_milestones_cents: tuple[int, ...]
    growth_label_months: int = Field(gt=0)
    growth_label_rate: float

    @model_validator(mode="after")
    def _check(self) -> ProductsBalance:
        if sorted(self.tag) != sorted(PRODUCT_TAGS):
            raise ValueError(f"tag must define exactly {list(PRODUCT_TAGS)}")
        if any(r < 0 for r in self.seller_rate.values()):
            raise ValueError("seller_rate values must be non-negative")
        milestones = list(self.arr_milestones_cents)
        if milestones != sorted(set(milestones)) or any(m <= 0 for m in milestones):
            raise ValueError("arr_milestones_cents must be positive and strictly increasing")
        return self


class MarketBalance(_Frozen):
    gamma: float = Field(gt=0)
    awareness_floor: float = Field(ge=0)
    awareness_scale: float = Field(ge=0, le=1)
    demand_noise_sd: float = Field(ge=0)
    gap_divisor: float = Field(gt=0)
    low_quality_at: float = Field(ge=0, le=100)
    low_quality_churn_mult: float = Field(ge=0)
    sunset_churn_mult: float = Field(ge=0)


SERIES = ("seed", "a", "b", "c", "d")  # priced rounds, in order (14.5; c and d M10, 20.2)
type Series = Literal["seed", "a", "b", "c", "d"]


class StagesBalance(_Frozen):
    arr_cents: dict[int, int]
    funding: dict[int, Series] = Field(default_factory=dict)  # M4: a closed round's stage (14.8)

    @model_validator(mode="after")
    def _check(self) -> StagesBalance:
        ordered = [self.arr_cents[k] for k in sorted(self.arr_cents)]
        if ordered != sorted(ordered) or any(v <= 0 for v in ordered):
            raise ValueError("arr_cents must be positive and rise with the stage")
        return self


class FloorCents(_Frozen):
    no_product: int = Field(gt=0)
    live: int = Field(gt=0)


class SafeBalance(_Frozen):
    min_cents: int = Field(gt=0)
    max_cents: int = Field(gt=0)
    optimism: float = Field(gt=0)
    steepness: float = Field(gt=0)
    fee_cents: int = Field(ge=0)
    hint_bands: Span
    max_fraction: float = Field(gt=0, lt=1)

    @model_validator(mode="after")
    def _check(self) -> SafeBalance:
        if self.min_cents > self.max_cents:
            raise ValueError("safe.min_cents must not exceed safe.max_cents")
        return self


class RoundBalance(_Frozen):
    open_turns: int = Field(gt=0)
    valuation_noise_sd: float = Field(ge=0)
    max_amount_of_pre: float = Field(gt=0, le=1)
    max_response: float = Field(gt=0, le=1)
    gate_arr_cents: dict[Series, int]
    fee_min_cents: int = Field(ge=0)
    fee_bp: int = Field(ge=0, le=BP_DENOMINATOR)
    typical_cents: dict[Series, Span]  # guidance only (14.5 table)
    heat_max: float = Field(ge=1)  # M4c: most a Series A or B's ARR / gate multiplies response
    heat_seed_live: float = Field(ge=1)  # M4c: a seed's heat with a live product
    # M72 (review 12 item 22): while the IPO window is shut, a seed's live heat needs this ARR,
    # and a seed below it answers at heat_seed_bust
    bust_seed_gate_arr_cents: int = Field(default=0, ge=0)
    heat_seed_bust: float = Field(default=1.0, gt=0, le=1)


class FinanceBalance(_Frozen):
    initial_fd_shares: int = Field(gt=0)
    pool_target_bp: int = Field(ge=0, lt=BP_DENOMINATOR)
    vesting_months: int = Field(gt=0)
    cliff_months: int = Field(ge=0)
    retention_slope: float = Field(ge=0)
    retention_floor: float = Field(ge=0, le=1)
    growth_window_months: int = Field(gt=0)
    new_revenue_growth: float = Field(ge=0)
    multiple_base: float = Field(ge=0)
    multiple_per_growth: float = Field(ge=0)
    multiple_min: float = Field(ge=0)
    multiple_max: float = Field(gt=0)
    floor_cents: FloorCents
    floor_per_head_cents: int = Field(ge=0)
    floor_head_cap: int = Field(ge=0)
    safe: SafeBalance
    round: RoundBalance

    @model_validator(mode="after")
    def _check(self) -> FinanceBalance:
        if self.cliff_months > self.vesting_months:
            raise ValueError("cliff_months must not exceed vesting_months")
        if self.multiple_min > self.multiple_max:
            raise ValueError("multiple_min must not exceed multiple_max")
        return self


class RunwayTerm(_Frozen):
    min_months: float = Field(ge=0)
    points: float


class SeatCounts(_Frozen):
    common: int = Field(ge=1)
    investor: int = Field(ge=0)
    independent: int = Field(ge=0)


class BoardBalance(_Frozen):
    start: float = Field(ge=0, le=SCORE_MAX)
    rate: float = Field(gt=0, le=1)
    target_base: float
    growth_weight: float = Field(ge=0)
    expected_growth: dict[Series, float]
    runway_terms: tuple[RunwayTerm, ...] = Field(min_length=1)
    no_product_penalty: float
    no_product_after_turns: int = Field(ge=0)
    down_round_hit: float
    warning_below: float = Field(ge=0, le=SCORE_MAX)
    removal_below: float = Field(ge=0, le=SCORE_MAX)
    removal_months: int = Field(gt=0)
    meeting_months: tuple[int, ...]
    history_months: int = Field(gt=0)
    trend_points: float = Field(ge=0)
    seats: dict[Series, SeatCounts]
    max_seats: int = Field(ge=1)  # M10 (20.2): the most seats a board has, the founder's included
    director_role: str
    director_level: str

    @model_validator(mode="after")
    def _check(self) -> BoardBalance:
        mins = [t.min_months for t in self.runway_terms]
        if mins != sorted(mins, reverse=True) or mins[-1] != 0:
            raise ValueError("runway_terms must run from the most months down to 0")
        if any(not 1 <= m <= MONTHS_PER_YEAR for m in self.meeting_months):
            raise ValueError("meeting_months must be calendar months 1..12")
        if sorted(self.expected_growth) != sorted(SERIES) or sorted(self.seats) != sorted(SERIES):
            raise ValueError(f"expected_growth and seats must cover {list(SERIES)}")
        if self.director_level not in LEVELS:
            raise ValueError(f"director_level must be one of {list(LEVELS)}")
        if any(c.common + c.investor + c.independent > self.max_seats for c in self.seats.values()):
            raise ValueError(f"no series may seat more than max_seats ({self.max_seats})")
        return self


class BankruptcyBalance(_Frozen):
    months: int = Field(gt=0)
    bridge_burn_months: float = Field(gt=0)
    bridge_cap_of_post: float = Field(gt=0)
    bridge_min_confidence: float = Field(ge=0, le=SCORE_MAX)
    bridge_open_turns: int = Field(gt=0)


# --- Rivals (formulas.md section 15, M5) -----------------------------------------------------

PERSONALITIES = ("aggressive", "fast_follower", "premium", "cost_leader")  # 15.3 (acquirer: v2)
RIVAL_ACTIONS = (
    "price_cut",
    "price_rise",
    "feature_push",
    "quality_push",
    "brand_push",
    "enter_segment",
    "cut_costs",
    "poach",
)  # formulas.md 15.3, in scoring order (ties go to the earlier action)
FUNCTIONS = ("builder", "seller", "marketer")  # 15.1 workforce pool functions


class RivalNeedBalance(_Frozen):
    price_cut_drop: float = Field(gt=0)
    price_rise_lead: float
    price_rise_span: float = Field(gt=0)
    feature_gap: float = Field(gt=0)
    quality_gap: float = Field(gt=0)
    brand_gap: float = Field(gt=0)
    enter_unserved: float = Field(ge=0, le=1)
    enter_span: float = Field(gt=0)
    enter_cash_months: float = Field(ge=0)
    cut_costs_months: float = Field(ge=0)
    cut_costs_span: float = Field(gt=0)
    poach_gain: float = Field(gt=0)


class StartupBalance(_Frozen):
    found_rate: float = Field(ge=0, le=1)
    max_alive: int = Field(ge=0)
    team: Span
    cash_cents: Span
    raise_months: float = Field(gt=0)
    raise_chance: float = Field(ge=0, le=1)
    slump_climate: float = Field(default=0.0, ge=0)  # M73 (60.3 T2): below it, a funding slump
    slump_chance: float = Field(default=1.0, ge=0, le=1)  # ...raise_chance x this
    low_cash_months: float = Field(ge=0)
    salary_mult: float = Field(gt=0)
    personalities: tuple[str, ...] = Field(min_length=1)
    start_feature_share: float = Field(ge=0, le=1)  # M15a: of F_exp(t) - F0 at founding
    small_staff: int = Field(ge=1)  # M15a: below this many people a startup is small
    small_months: int = Field(ge=1)  # M15a: consecutive small months before it closes


class PoachBalance(_Frozen):
    offer_mult: float = Field(gt=0)
    pay_premium: float = Field(ge=0)  # M71r-A: share over current pay, x appetite
    top_fraction: float = Field(gt=0, le=1)
    seat_holder_weight: float = Field(ge=0)  # M10d: a seat holder's weight in the target draw
    ask_mult: float = Field(gt=0)
    leave_penalty: float
    key_builder_quality_hit: float = Field(ge=0)
    bands: Span
    candidates: Span
    salary_weight: float
    morale_mid: float
    morale_divisor: float = Field(gt=0)
    loyalty_mid: float
    loyalty_divisor: float = Field(gt=0)
    options_weight: float
    steepness: float = Field(gt=0)


class RivalsBalance(_Frozen):
    prelaunch_cash_months: float = Field(ge=0)  # M50 (60.2)
    prelaunch_after_months: float = Field(ge=0)  # M50b (60.6): runway past the first launch
    act_threshold: float
    noise_sd: float = Field(ge=0)
    cooldown_turns: int = Field(ge=0)
    push_turns: int = Field(gt=0)
    window_turns: int = Field(gt=0)
    need: RivalNeedBalance
    weights: dict[str, dict[str, float]]
    price_factor: dict[str, float]
    price_cut: float = Field(gt=0)
    price_rise: float = Field(gt=0)
    push_pool_growth: float = Field(ge=0)
    brand_push_marketing: float = Field(ge=0)
    cut_costs_pools: float = Field(ge=0, lt=1)
    cut_costs_marketing: float = Field(ge=0, le=1)
    feature_push_rate: float = Field(ge=0)
    quality_push_rate: float = Field(ge=0)
    brand_push_rate: float = Field(ge=0)
    cut_costs_drag: float = Field(ge=0)
    qcap_per_skill: float = Field(gt=0)
    function_mix: dict[str, dict[str, float]]
    function_roles: dict[str, str]
    pool_morale: float = Field(ge=0, le=100)  # tunable-exempt: morale scale 0-100
    pool_skill_other: float = Field(ge=1, le=20)  # tunable-exempt: attribute scale 1-20
    start_marketing_share: float = Field(ge=0, le=1)
    # M72: share of the gap to the headcount its revenue pays for that an incumbent closes a month
    follow_revenue_share: float = Field(default=0.0, ge=0, le=1)
    follow_revenue_categories: tuple[str, ...] = ()  # M72: categories whose costs are 15.1's
    key_people: int = Field(ge=0)
    key_people_levels: dict[str, float]
    free_agent_months: int = Field(ge=0)
    startup: StartupBalance
    poach: PoachBalance
    money_bands_months: Span
    stance_turns: int = Field(ge=0)
    headcount_round: int = Field(gt=0)
    headcount_round_above: int = Field(ge=0)

    @model_validator(mode="after")
    def _check(self) -> RivalsBalance:
        for name, table in (("weights", self.weights), ("price_factor", self.price_factor)):
            if sorted(table) != sorted(PERSONALITIES):
                raise ValueError(f"rivals.{name} must define exactly {list(PERSONALITIES)}")
        for personality, weights in self.weights.items():
            if sorted(weights) != sorted(RIVAL_ACTIONS):
                raise ValueError(f"rivals.weights.{personality} must define {list(RIVAL_ACTIONS)}")
        for category, mix in self.function_mix.items():
            if sorted(mix) != sorted(FUNCTIONS) or abs(sum(mix.values()) - 1) > WEIGHT_TOLERANCE:
                raise ValueError(f"rivals.function_mix.{category} must split 1 over {FUNCTIONS}")
        if sorted(self.function_roles) != sorted(FUNCTIONS):
            raise ValueError(f"rivals.function_roles must define exactly {list(FUNCTIONS)}")
        unknown = sorted(set(self.key_people_levels) - set(LEVELS))
        if unknown:
            raise ValueError(f"rivals.key_people_levels has unknown levels {unknown}")
        bad = sorted(set(self.startup.personalities) - set(PERSONALITIES))
        if bad:
            raise ValueError(f"rivals.startup.personalities has unknown personalities {bad}")
        return self


class TriggerBalance(_Frozen):
    """One trigger's thresholds (formulas.md 16.2); unused fields stay None."""

    below: float | None = None
    span: float | None = Field(default=None, gt=0)
    at_most: float | None = None
    at_least: float | None = None
    strength: float | list[float] | None = None
    top_fraction: float | None = Field(default=None, gt=0, le=1)
    tenure_months: int | None = Field(default=None, ge=0)
    unit_size: int | None = Field(default=None, ge=2)
    months: list[float] | None = None


class CrisisBalance(_Frozen):
    """Critical events from crises (formulas.md 23.3, M10b)."""

    key_exit_top_fraction: float = Field(gt=0, le=1)
    breach_chance: float = Field(ge=0, le=1)
    breach_min_customers: float = Field(ge=0)
    security_full_at: float = Field(gt=0)
    outage_chance: float = Field(ge=0, le=1)
    outage_max_quality: float = Field(ge=0)
    outage_min_customers: float = Field(ge=0)


AUTHORITY_SEATS = (
    "cto",
    "cro",
    "cmo",
    "coo",
    "cfo",
    "cpo",
)  # seats that take authority (24.1; CPO M13b 27.1)


class ExecQuality(_Frozen):
    base: float = Field(ge=0, le=1)
    per_score: float = Field(ge=0)
    min: float = Field(ge=0, le=1)
    max: float = Field(ge=0, le=1)


class ExecAuthorityBalance(_Frozen):
    """Executives with authority (formulas.md 24, M10c)."""

    change_energy: int = Field(ge=0)
    energy_per_month: int = Field(gt=0)
    quality: ExecQuality
    mistake_budget_off: float = Field(ge=0, le=1)
    report_months: int = Field(gt=0)
    plan_hires: int = Field(gt=0)
    memory_months: int = Field(gt=0)
    move_margin: float = Field(ge=1)
    price_step_pct: float = Field(ge=0)
    lease_seats: int = Field(gt=0)
    repay_share: float = Field(ge=0, le=1)
    loan_share: float = Field(gt=0, le=1)
    defaults: dict[str, dict[str, Any]]

    @model_validator(mode="after")
    def _check(self) -> ExecAuthorityBalance:
        if sorted(self.defaults) != sorted(AUTHORITY_SEATS):
            raise ValueError(f"exec_authority.defaults must cover {list(AUTHORITY_SEATS)}")
        return self


class AutomationArea(_Frozen):
    """One automatable area (formulas.md 40.1, M27a)."""

    label: str = Field(min_length=1)
    seat: str | None = None  # the seat whose holder owns it (18.3); None: none
    roles: tuple[str, ...]  # lead roles (40.1)
    energy: int = Field(gt=0)  # an owner's energy a month to run it (40.3)
    weights: dict[str, float]  # the area score's skill weights, summing to 1 (40.3)
    kpis: tuple[str, ...] = Field(min_length=1)  # the digest's KPIs (40.4)
    rule: str = Field(min_length=1)  # the engine rule (40.6)
    events: tuple[str, ...] = ()  # event categories it answers (40.5)
    guardrails: dict[str, float] = {}  # M27b (40.7): the rule's guardrail defaults, by key
    subsidiary: bool = False  # M27b: automatable inside a subsidiary of the group too

    @model_validator(mode="after")
    def _check(self) -> AutomationArea:
        if abs(sum(self.weights.values()) - 1) > WEIGHT_TOLERANCE:
            raise ValueError(f"automation area {self.label!r}: weights must sum to 1")
        if any(w < 0 for w in self.weights.values()):
            raise ValueError(f"automation area {self.label!r}: weights must not be negative")
        if self.seat is not None and self.seat not in AUTHORITY_SEATS:
            raise ValueError(f"automation area {self.label!r}: unknown seat {self.seat!r}")
        return self


class AutomationBalance(_Frozen):
    """Automation everywhere (formulas.md 40, M27a)."""

    lead_min_level: str
    change_energy: int = Field(ge=0)
    take_back_months: int = Field(ge=0)
    take_back_ego: float = Field(ge=1, le=20)  # tunable-exempt: attribute scale 1-20
    take_back_morale: float = Field(ge=0)
    default_limit_bp: int = Field(ge=0)
    limit_round_cents: int = Field(gt=0)
    min_limit_cents: int = Field(ge=0)
    monthly_limit_mult: int = Field(gt=0)
    commitment_months: int = Field(gt=0)
    layoff_share: float = Field(gt=0, le=1)
    long_contract_months: int = Field(gt=0)
    proposal_months: int = Field(gt=0)
    repropose_months: int = Field(ge=0)
    owner_energy: int = Field(gt=0)
    quality: ExecQuality
    mistake_off: float = Field(ge=0, le=1)
    price_band: float = Field(ge=0, le=1)
    price_step: float = Field(gt=0, le=1)
    churn_low: float = Field(ge=0, le=1)
    research_budget_bp: int = Field(ge=0)
    research_stop_months: int = Field(gt=0)
    cloud_band: tuple[float, float]
    cloud_step: float = Field(gt=0, le=1)
    regions_every_months: int = Field(gt=0)
    research_every_months: int = Field(gt=0)
    digest_lines: int = Field(gt=0)
    areas: dict[str, AutomationArea]

    @model_validator(mode="after")
    def _check(self) -> AutomationBalance:
        if self.lead_min_level not in LEVELS:
            raise ValueError(f"automation.lead_min_level must be one of {list(LEVELS)}")
        lo, hi = self.cloud_band
        if not 0 <= lo < hi <= 1:
            raise ValueError("automation.cloud_band must be 0 <= low < high <= 1")
        if not self.areas:
            raise ValueError("automation.areas must list at least one area")
        return self


class SuccessionBalance(_Frozen):
    """Succession, and what the game says while the player is away (formulas.md 70, M76)."""

    proposal_sd: float = Field(ge=0)
    stalled_months: int = Field(ge=1)
    key_min_level: str
    key_exits: int = Field(ge=2)  # tunable-exempt: one person leaving is never a health stop
    key_exit_share: float = Field(ge=0, le=1)
    key_exit_months: int = Field(ge=1)
    headcount_fall: float = Field(gt=0, lt=1)
    headcount_months: int = Field(ge=1)
    headcount_min_loss: int = Field(ge=1)
    at_risk_morale: float = Field(ge=0, le=100)  # tunable-exempt: the morale scale

    @model_validator(mode="after")
    def _check(self) -> SuccessionBalance:
        if self.key_min_level not in LEVELS:
            raise ValueError(f"succession.key_min_level must be one of {list(LEVELS)}")
        return self


class PitchSpread(_Frozen):
    at_zero: float = Field(ge=0)
    per_score: float = Field(ge=0)
    min: float = Field(ge=0)


class PitchBalance(_Frozen):
    """Executives' pitches (formulas.md 27.1, M13b)."""

    base: float = Field(ge=0, le=1)
    per_ambition: float = Field(ge=0)
    chance_clamp: tuple[float, float]
    ambition_neutral: float = Field(ge=1, le=20)  # tunable-exempt: attribute scale 1-20
    decline_morale: float = Field(ge=0)
    decline_morale_ego: float = Field(ge=0)
    ego_at: float = Field(ge=1, le=20)  # tunable-exempt: attribute scale 1-20
    record_months: int = Field(gt=0)
    cost_months: int = Field(gt=0)
    auto_approve_cash_bp: int = Field(ge=0)
    spread: PitchSpread
    team_builders: int = Field(gt=0)
    sunset_months: int = Field(gt=0)
    dc_use: float = Field(gt=0, le=1)
    dc_months: int = Field(gt=0)
    plant_share: float = Field(gt=0, le=1)
    plant_months: int = Field(gt=0)
    campaign_months: int = Field(gt=0)
    campaign_share: float = Field(gt=0)
    campaign_min_cents: int = Field(ge=0)
    campaign_brand_gap: float = Field(ge=0)
    office_seats: int = Field(gt=0)
    new_product_share: float = Field(gt=0, le=1)
    team_ready_months: int = Field(ge=0)
    region_capture: float = Field(gt=0)
    region_fit_without_office: float = Field(gt=0, le=1)
    campaign_awareness_pct: float = Field(ge=0)
    campaign_brand_pct: float = Field(ge=0)
    campaign_lift: float = Field(ge=0)
    buyback_share: float = Field(gt=0, le=1)
    research_roles: dict[str, str]

    @model_validator(mode="after")
    def _check(self) -> PitchBalance:
        lo, hi = self.chance_clamp
        if not 0 <= lo <= hi <= 1:
            raise ValueError("pitch.chance_clamp: 0 <= low <= high <= 1")
        return self


class EventsBalance(_Frozen):
    """Event director, effect caps and storylines (formulas.md 16)."""

    count_weights: list[float]
    category_repeat_factor: float = Field(ge=0)
    template_cooldown_turns: int = Field(ge=0)
    person_cooldown_turns: int = Field(ge=0)
    critical_gap_turns: int = Field(ge=0)
    major_from: float = Field(ge=0, le=1)
    light_tone_chance_bp: int = Field(ge=0, le=10_000)  # tunable-exempt: basis-point scale
    max_storylines: int = Field(ge=0)
    summary_words: int = Field(gt=0)
    body_words: int = Field(gt=0)
    recent_summaries: int = Field(ge=0)
    trigger: dict[str, TriggerBalance]
    caps: dict[str, list[float]]
    cash_revenue_months: float = Field(ge=0)
    cash_gain_share: float = Field(ge=0, le=1)
    effect_size_bounds: Span
    modifier_months: list[int]  # M10b (23.2): the longest a modifier runs, by severity
    crisis: CrisisBalance  # M10b (23.3)

    @model_validator(mode="after")
    def _check(self) -> EventsBalance:
        counts, tolerance = 4, 1e-9  # tunable-exempt: 0-3 events (16.1), float tolerance
        if len(self.count_weights) != counts or abs(sum(self.count_weights) - 1) > tolerance:
            raise ValueError("events.count_weights: four probabilities (0-3 events) summing to 1")
        if sorted(self.trigger) != sorted(TRIGGERS):
            raise ValueError(f"events.trigger must cover exactly {list(TRIGGERS)}")
        # M10: loan effects are shares of debt.breach's sizes, not capped here (20.3).
        sized = sorted(set(EFFECT_TYPES) - set(VALUELESS) - {"resign"} - set(LOAN_EFFECTS))
        if sorted(self.caps) != sized:
            raise ValueError(f"events.caps must cover exactly {sized}")
        for effect, caps in self.caps.items():
            if len(caps) != len(SEVERITIES) or any(c <= 0 for c in caps) or caps != sorted(caps):
                raise ValueError(f"events.caps.{effect}: three rising positive caps")
        months = self.modifier_months
        if len(months) != len(SEVERITIES) or any(m < 1 for m in months) or months != sorted(months):
            raise ValueError("events.modifier_months: three rising positive month counts")
        return self

    def cap(self, effect: str, severity: str) -> float:
        return self.caps[effect][SEVERITIES.index(severity)]

    def max_months(self, severity: str) -> int:
        """The longest a modifier of this severity runs (23.2)."""
        return self.modifier_months[SEVERITIES.index(severity)]


class RelationshipsBalance(_Frozen):
    """Relationships between unit-mates and manager links (formulas.md 16.7)."""

    start_base: float
    start_per_temperament: float = Field(ge=0)
    start_clamp: Span
    drift: float = Field(ge=0, le=1)
    tag_push: dict[str, float]
    politician_ambition_at: float = Field(ge=1, le=20)  # tunable-exempt: attribute scale 1-20
    morale_weight: float = Field(ge=0)
    morale_cap: float = Field(ge=0)
    label_bounds: list[float]
    range: Span

    @model_validator(mode="after")
    def _check(self) -> RelationshipsBalance:
        labels = 5  # tunable-exempt: hostile, strained, neutral, good, close (16.7)
        if len(self.label_bounds) != labels - 1 or self.label_bounds != sorted(self.label_bounds):
            raise ValueError("relationships.label_bounds: four rising bounds")
        return self


# --- Capital and macro (formulas.md section 20, M10) -----------------------------------------


class Ar1Balance(_Frozen):
    """x' = mean + phi (x - mean) + N(0, shock_sd), clamped to bounds (20.1)."""

    mean: float
    phi: float = Field(ge=0, le=1)
    shock_sd: float = Field(ge=0)
    bounds: Span

    @model_validator(mode="after")
    def _check(self) -> Ar1Balance:
        if not self.bounds.lo <= self.mean <= self.bounds.hi:
            raise ValueError("an AR(1) mean must lie inside its bounds")
        return self


class DownturnBalance(_Frozen):
    monthly: float = Field(ge=0, le=1)
    gap_months: int = Field(ge=0)
    months: int = Field(gt=0)
    rate: float
    climate: float
    confidence: float


class MacroBalance(_Frozen):
    history_months: int = Field(gt=0)
    rate: Ar1Balance
    climate: Ar1Balance
    confidence: Ar1Balance
    ai_change: Ar1Balance
    confidence_exponent: float = Field(ge=0)
    confidence_segments: tuple[str, ...]
    downturn: DownturnBalance


class VentureDebtBalance(_Frozen):
    window_turns: int = Field(gt=0)
    max_of_round_bp: int = Field(gt=0, le=BP_DENOMINATOR)
    spread_bp: int = Field(ge=0)
    term_months: int = Field(gt=0)
    interest_only_months: int = Field(ge=0)
    warrant_bp: int = Field(ge=0, lt=BP_DENOMINATOR)
    covenant_burn_months: float = Field(ge=0)

    @model_validator(mode="after")
    def _check(self) -> VentureDebtBalance:
        if self.interest_only_months >= self.term_months:
            raise ValueError("interest_only_months must be shorter than term_months")
        return self


class BankLoanBalance(_Frozen):
    stage: int = Field(ge=0)
    profit_months: int = Field(gt=0)
    max_of_arr_bp: int = Field(gt=0)
    spread_bp: int = Field(ge=0)
    term_months: int = Field(gt=0)
    covenant_profit_months: int = Field(gt=0)
    covenant_cash_bp: int = Field(ge=0)


class BreachBalance(_Frozen):
    waiver_fee_bp: int = Field(ge=0, le=BP_DENOMINATOR)
    rate_up_bp: int = Field(ge=0)
    repay_bp: int = Field(ge=0, le=BP_DENOMINATOR)
    cure_months: int = Field(ge=0)
    call_window_months: int = Field(ge=0)


class DebtBalance(_Frozen):
    take_energy: int = Field(ge=0)
    repay_energy: int = Field(ge=0)
    venture: VentureDebtBalance
    bank: BankLoanBalance
    min_cents: int = Field(gt=0)
    breach: BreachBalance


class OfficeBalance(_Frozen):
    """Offices (formulas.md 19.2, M9)."""

    seat_sizes: tuple[int, ...] = Field(min_length=1)
    lease_discount: float = Field(gt=0)
    fit_out_months: int = Field(ge=0)
    close_penalty_months: int = Field(ge=0)
    crowded_morale: float
    lease_energy: int = Field(ge=0)
    close_energy: int = Field(ge=0)
    assign_energy: int = Field(ge=0)


class RegionalMarketsBalance(_Frozen):
    """Regional markets (formulas.md 19.4-19.5, M9)."""

    localize_cents: int = Field(ge=0)
    localize_scope: float = Field(gt=0)
    localize_months: int = Field(ge=0)
    localize_slowdown: float = Field(ge=0, le=1)
    launch_energy: int = Field(ge=0)
    foreign_awareness: float = Field(ge=0, le=1)
    no_marketing_awareness: float = Field(ge=0, le=1)  # M10b (23.5)
    presence_people: int = Field(ge=0)
    neighbour_sellers: float = Field(ge=0, le=1)
    cross_region_step: float = Field(ge=0)
    cross_region_floor: float = Field(ge=0, le=1)
    # M43a (54.1): market ceilings and long-run growth
    ceiling_share: dict[str, float]  # category|default -> share of a region's GDP
    ceiling_start_year: int  # ceilings apply from January of this year (PM, 2026-11-18)
    era_ceiling_lift: float = Field(ge=0)  # ceiling x (1 + this x eras arrived)
    gdp_growth: dict[str, float]  # region -> nominal growth a year after macro history
    mature_start_year: int
    mature_half_life_years: float = Field(gt=0)
    mature_gdp_growth: float = Field(ge=0)
    mature_premium: dict[str, float]  # category|default -> fraction a year above the economy
    tech_share_max: float = Field(gt=0)  # 54.4 target 1
    non_tech: tuple[str, ...]  # category keys or families outside target 1's sum

    @model_validator(mode="after")
    def _ceilings(self) -> RegionalMarketsBalance:
        if self.ceiling_share and "default" not in self.ceiling_share:
            raise ValueError("markets.ceiling_share needs a default")
        if any(v <= 0 for v in self.ceiling_share.values()):
            raise ValueError("markets.ceiling_share must be positive")
        if self.mature_premium and "default" not in self.mature_premium:
            raise ValueError("markets.mature_premium needs a default")
        return self

    def ceiling_of(self, category: str) -> float:
        return self.ceiling_share.get(category, self.ceiling_share.get("default", 0.0))

    def premium_of(self, category: str) -> float:
        return self.mature_premium.get(category, self.mature_premium.get("default", 0.0))


class RegionEntryBalance(_Frozen):
    unserved: float = Field(ge=0, le=1)
    span: float = Field(gt=0)
    cash_months: float = Field(ge=0)
    cooldown_turns: int = Field(ge=0)


class GeoBalance(_Frozen):
    """Cities and geography (formulas.md 19.1, 19.3, 19.6, M9)."""

    default_hq_city: str
    pay_level: float = Field(gt=0)
    local_candidates: float = Field(ge=0, le=1)
    region_entry: RegionEntryBalance


class WagesBalance(_Frozen):
    """M72 (review 12 item 23): wages after macro_history.yaml's wage history ends."""

    # fraction a year taken from north_america's nominal GDP growth for wages per head
    population_growth: float = Field(default=0.0, ge=0, lt=1)


class EconomyScaleBalance(_Frozen):
    """The game's economy against the real one (M34, PM ruling 2026-11-15): real-world money and
    user thresholds (a regulator's) are multiplied by these before the game compares them."""

    money: float = Field(gt=0, le=1)
    users: float = Field(gt=0, le=1)


class Balance(_Frozen):
    company: CompanyBalance
    costs: CostsBalance  # M4c (formulas.md 8)
    scenario: dict[str, ScenarioBalance]
    difficulty: dict[str, DifficultyBalance]
    backup: BackupBalance
    retention: RetentionBalance
    holiday: HolidayBalance  # M7b (formulas.md 17.1)
    exec_authority: ExecAuthorityBalance  # M10c (formulas.md 24)
    pitch: PitchBalance  # M13b (formulas.md 27.1)
    inbox: InboxBalance  # M10b (formulas.md 23.1)
    coo: CooBalance  # M7b (formulas.md 17.3)
    people: PeopleBalance
    payroll: PayrollBalance
    growth: GrowthBalance
    reveal: RevealBalance
    founder: FounderBalance
    hiring: HiringBalance
    morale: MoraleBalance
    resign: ResignBalance
    tags: TagsBalance
    org: OrgBalance
    delegates: DelegatesBalance
    products: ProductsBalance
    market: MarketBalance
    stages: StagesBalance
    finance: FinanceBalance
    board: BoardBalance
    bankruptcy: BankruptcyBalance
    rivals: RivalsBalance  # M5 (formulas.md 15)
    strategy: StrategyBalance  # M62 (formulas.md 67): rivals with strategies
    relations: RelationsBalance  # M62 (formulas.md 67.5): the relations ledger
    events: EventsBalance  # M6 (formulas.md 16)
    relationships: RelationshipsBalance  # M6 (formulas.md 16.7)
    exec_seats: ExecSeatsBalance  # M8 (formulas.md 18.3)
    macro: MacroBalance  # M10 (formulas.md 20.1)
    debt: DebtBalance  # M10 (formulas.md 20.3)
    office: OfficeBalance  # M9 (formulas.md 19.2)
    markets: RegionalMarketsBalance  # M9 (formulas.md 19.4-19.5)
    geo: GeoBalance  # M9 (formulas.md 19.1, 19.3, 19.6)
    facility: FacilityBalance  # M12a (formulas.md 22.2, 22.5)
    supply: SupplyBalance  # M12a (formulas.md 22.4)
    compute: ComputeBalance  # M12a (formulas.md 22.1, 22.3)
    hardware: HardwareBalance  # M12b (formulas.md 26.1-26.2)
    chips: ChipsBalance  # M12b (formulas.md 26.3)
    rnd: RndBalance  # M11 (formulas.md 21)
    ipo: IpoBalance  # M13 (formulas.md 25.1-25.2)
    public: PublicBalance  # M13 (formulas.md 25.3-25.5, 25.7)
    ceo: CeoBalance  # M13 (formulas.md 25.6)
    mna: MnaBalance  # M14 (formulas.md 28.1-28.3, 28.6-28.7)
    antitrust: AntitrustBalance  # M14 (formulas.md 28.4)
    integration: IntegrationBalance  # M14 (formulas.md 28.5)
    press: PressBalance  # M14b (formulas.md 29.1, 29.3)
    score: ScoreBalance  # M15b (formulas.md 30.1)
    rank: RankBalance  # M15b (formulas.md 30.4)
    sandbox: SandboxBalance  # M15b (formulas.md 30.2)
    challenges: ChallengesBalance  # M51 (formulas.md 63.2)
    editor: EditorBalance  # M52 (formulas.md 66.1): the editor's ranges
    story: StoryBalance  # M15b addendum 12: rival CEO storylines
    serial: SerialBalance  # M15b addendum 10: founding again after an exit
    promise: PromiseBalance  # M14b (formulas.md 29.2)
    feud: FeudBalance  # M14b (formulas.md 29.4)
    recruit: RecruitBalance  # M14b (formulas.md 29.5)
    stress: StressBalance  # M24 (formulas.md 32.1)
    personal: PersonalBalance  # M24 (formulas.md 32.2)
    foundation: FoundationBalance  # M24 (formulas.md 32.3)
    persona: PersonaBalance  # M24 (formulas.md 32.4)
    influence: InfluenceBalance  # M24 (formulas.md 32.5)
    angel: AngelBalance  # M26 (formulas.md 37.2)
    family_office: FamilyOfficeBalance  # M26 (formulas.md 37.4)
    group: GroupBalance  # M16 (formulas.md 31)
    commodity: CommodityBalance  # M17 (formulas.md 33.1-33.3)
    offtake: OfftakeBalance  # M17 (formulas.md 33.3)
    power: PowerBalance  # M17 (formulas.md 33.5)
    geology: GeologyBalance  # M18 (formulas.md 34.1)
    exploration: ExplorationBalance  # M18 (formulas.md 34.2-34.3)
    refining: RefiningBalance  # M20 (formulas.md 36)
    geopolitics: GeopoliticsBalance  # M22 (formulas.md 39)
    mining: MiningBalance  # M19 (formulas.md 35)
    fab: FabBalance  # M21 (formulas.md 38)
    contracts: ContractsBalance  # M23a: breaking contracts, counterparties, foundry contracts
    automation: AutomationBalance  # M27a (formulas.md 40)
    world: WorldBalance  # M28 (formulas.md 41): chain companies, groups, bids, cycles
    family: FamilyBalance  # M36 (formulas.md 45.1-45.7)
    estate_tax: dict[str, EstateRegion]  # M36 (formulas.md 45.6): by home region
    platforms: PlatformsBalance  # M31 (formulas.md 44): platforms and ecosystems
    regulation: RegulationBalance  # M34 (formulas.md 48): regulation with teeth
    medical: MedicalBalance  # M41 (formulas.md 50): medical devices
    economy_scale: EconomyScaleBalance  # M34: real thresholds read in the game's economy
    wages: WagesBalance = WagesBalance()  # M72: wages after the wage history (item 23)
    equipment: EquipmentBalance  # M33 (formulas.md 47): semiconductor equipment
    vehicles: VehiclesBalance  # M38 (formulas.md 49): electric vehicles
    dynasty: DynastyBalance  # M37 (formulas.md 52): dynasty mode, 2040-2069
    robotics: RoboticsBalance  # M39 (formulas.md 53): robotics and robotaxis
    pharma: PharmaBalance  # M42 (formulas.md 55): pharmaceuticals
    space: SpaceBalance  # M40 (formulas.md 56): space and satellites
    telecom: TelecomBalance  # M53 (formulas.md 62): telecom
    scaleview: ScaleviewBalance  # M78 (formulas.md 72): honest scale
    fx: FxBalance  # M54 (formulas.md 64.4, ADR-0025): currencies and hedging
    finserv: FinservBalance  # M54 (formulas.md 64.1-64.3, 64.5): banking, payments, insurance
    media: MediaBalance  # M55 (formulas.md 65): media and entertainment
    government: GovernmentBalance  # M44 (formulas.md 57): defence and government contracts
    conglomerate: ConglomerateBalance  # M43: the conglomerate view's industries
    negotiation: NegotiationBalance  # M47 (formulas.md 58): negotiations by conversation
    llm: LlmBalance  # M47 (ADR-0023): the conversations' own monthly LLM cap
    meetings: MeetingsBalance  # M48 (formulas.md 59): board meetings, earnings calls, investor days
    talks: TalksBalance  # M49 (formulas.md 61): interviews, crisis conferences, one-to-ones
    careers: CareersBalance  # M63 (formulas.md 68): ambitions, contract talks, reasons
    promises: PromisesBalance  # M63 (68.5): promises to a person
    mentoring: MentoringBalance  # M63 (68.4): mentor pairs
    chemistry: ChemistryBalance  # M63 (68.4): a unit's chemistry
    talent: TalentBalance  # M70 (formulas.md 69): the talent pipeline
    succession: SuccessionBalance  # M76 (formulas.md 70)
    board_room: BoardRoomBalance  # M77 (formulas.md 71): expectations, decisions, requests

    @model_validator(mode="after")
    def _check_difficulties(self) -> Balance:
        if sorted(self.difficulty) != sorted(DIFFICULTY_LEVELS):
            raise ValueError(
                f"difficulty must define exactly {list(DIFFICULTY_LEVELS)}, "
                f"got {sorted(self.difficulty)}"
            )
        return self


# ---------------------------------------------------------------------------
# Seed data files
# ---------------------------------------------------------------------------

type AccountType = Literal["asset", "liability", "equity", "revenue", "expense"]


class Account(_Frozen):
    code: str = Field(pattern=r"^\d{4}_[a-z][a-z0-9_]*$")
    name: str = Field(min_length=1)
    type: AccountType


class CapTableGroup(_Frozen):
    name: str = Field(min_length=1, max_length=80)  # tunable-exempt: holder name column width
    shares: int = Field(gt=0)


class ScenarioSeed(_Frozen):
    lead: str  # investors.yaml firm key
    amount_cents: int = Field(gt=0)
    shares: int = Field(gt=0)


class ScenarioCapTable(_Frozen):
    """Shares at game start (formulas.md 14.2); the total is checked against FD at load."""

    founder: int = Field(gt=0)
    pool: int = Field(ge=0)
    others: tuple[CapTableGroup, ...] = ()
    seed: ScenarioSeed | None = None

    @property
    def total(self) -> int:
        seed = self.seed.shares if self.seed else 0
        return self.founder + self.pool + sum(g.shares for g in self.others) + seed


class Scenario(_Frozen):
    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    name: str = Field(min_length=1)
    description: str = Field(min_length=1)
    available_in: Literal["v1", "v3"]
    starting_equity_account: str  # credited when starting cash is posted on turn 0
    cap_table: ScenarioCapTable  # M4 (formulas.md 14.2)

    @property
    def selectable(self) -> bool:
        """Only v1 scenarios can be started in this release."""
        return self.available_in == "v1"


# --- People seed files (M1a) ----------------------------------------------------------------

_KEY = r"^[a-z][a-z0-9_]*$"
type Version = Literal["v1", "v3"]


class SkillDef(_Frozen):
    key: str = Field(pattern=_KEY)
    label: str = Field(min_length=1)
    short_label: str = Field(min_length=1)  # narrow table columns (People "Top skills")
    group: Literal["technical", "business", "leadership"]


class SkillsFile(_Frozen):
    skills: tuple[SkillDef, ...] = Field(min_length=1)


class TraitDef(_Frozen):
    key: str = Field(pattern=_KEY)
    label: str = Field(min_length=1)


class HiddenTraitDef(_Frozen):
    key: str = Field(pattern=_KEY)


class PersonalityFile(_Frozen):
    personality: tuple[TraitDef, ...] = Field(min_length=1)
    hidden: tuple[HiddenTraitDef, ...] = Field(min_length=1)
    work_styles: tuple[TraitDef, ...] = Field(min_length=1)


class InterestsFile(_Frozen):
    interests: tuple[TraitDef, ...] = Field(min_length=1)


class Region(_Frozen):
    key: str = Field(pattern=_KEY)
    label: str = Field(min_length=1)
    salary_multiplier_bp: int = Field(gt=0)
    # M19 (35.3, 35.4): the host government's royalty on a mine's revenue, and its resource
    # nationalism (0-1: how likely it takes or bans exports of strategic minerals)
    royalty_rate: float = Field(default=0.0, ge=0, le=1)
    resource_nationalism: float = Field(default=0.0, ge=0, le=1)


class RegionsFile(_Frozen):
    regions: tuple[Region, ...] = Field(min_length=1)


class CityDef(_Frozen):
    """A named tech hub (formulas.md 19.1, M9)."""

    key: str = Field(pattern=_KEY)
    label: str = Field(min_length=1)
    region: str
    salary_multiplier_bp: int = Field(gt=0)
    rent_index: float = Field(gt=0)
    talent_weight: float = Field(ge=0)
    talent: dict[str, float] = Field(default_factory=dict)  # skill group or skill -> points
    country: str | None = None  # countries.yaml key (M22, 39.1)


class CitiesFile(_Frozen):
    cities: tuple[CityDef, ...] = Field(min_length=1)
    region_growth: dict[str, float]
    home_city_region: dict[str, str] = Field(default_factory=dict)


type ProductFunction = Literal["builder", "seller", "marketer", "none"]  # formulas.md 11.3


class Role(_Frozen):
    key: str = Field(pattern=_KEY)
    label: str = Field(min_length=1)
    product_function: ProductFunction
    summary: str = Field(min_length=1)  # M10b (23.4): what the role does
    why_hire: str = Field(min_length=1)  # M10b (23.4): when to hire one
    primary: tuple[str, ...] = Field(min_length=1)
    secondary: tuple[str, ...]
    work_style: str
    work_style_weights: dict[str, float]
    interest_weights: dict[str, float]
    salary_band_mid_cents: dict[str, int]
    founder_fit: bool = True  # M27a: False keeps a lead role out of the founder's best fit (1)

    @model_validator(mode="after")
    def _check(self) -> Role:
        skills = self.primary + self.secondary
        if len(set(skills)) != len(skills):
            raise ValueError(f"role {self.key!r}: a skill is listed twice")
        for name, weights in (
            ("work_style_weights", self.work_style_weights),
            ("interest_weights", self.interest_weights),
        ):
            if any(w < 0 for w in weights.values()) or not any(w > 0 for w in weights.values()):
                raise ValueError(f"role {self.key!r}: {name} need a positive weight")
        if sorted(self.salary_band_mid_cents) != sorted(LEVELS):
            raise ValueError(f"role {self.key!r}: salary_band_mid_cents must cover {list(LEVELS)}")
        if any(v <= 0 for v in self.salary_band_mid_cents.values()):
            raise ValueError(f"role {self.key!r}: salary bands must be positive")
        return self


class RolesFile(_Frozen):
    roles: tuple[Role, ...] = Field(min_length=1)


class TagCondition(_Frozen):
    attr: str
    op: Literal[">=", "<="]
    value: float

    def holds(self, value: float) -> bool:
        return value >= self.value if self.op == ">=" else value <= self.value


class TagBoost(_Frozen):
    multiplier: float = Field(ge=0)
    when: tuple[TagCondition, ...] = Field(min_length=1)


class Tag(_Frozen):
    key: str = Field(pattern=_KEY)
    label: str = Field(min_length=1)
    base_bp: int = Field(ge=0)
    boost: TagBoost
    excludes: tuple[str, ...]
    reveal_text: str = Field(min_length=1)
    effect_note: str


class TagsFile(_Frozen):
    tags: tuple[Tag, ...] = Field(min_length=1)


class Background(_Frozen):
    key: str = Field(pattern=_KEY)
    label: str = Field(min_length=1)
    available_in: Version
    description: str = Field(min_length=1)
    bonuses: dict[str, float]
    default_allocation: dict[str, int]

    @property
    def selectable(self) -> bool:
        return self.available_in == "v1"


class PersonalityPreset(_Frozen):
    key: str = Field(pattern=_KEY)
    label: str = Field(min_length=1)
    description: str = Field(min_length=1)  # one line for the new-game preset card
    values: dict[str, float]


class BackgroundsFile(_Frozen):
    backgrounds: tuple[Background, ...] = Field(min_length=1)
    personality_presets: tuple[PersonalityPreset, ...] = Field(min_length=1)


class NamePool(_Frozen):
    first: tuple[str, ...] = Field(min_length=1)
    last: tuple[str, ...] = Field(min_length=1)


class NamesFile(_Frozen):
    names: dict[str, NamePool]
    companies: tuple[str, ...] = Field(min_length=1)  # rival startup names (M5, 15.4)


# --- Products and markets (M3): categories.yaml and incumbents.yaml -------------------------

type Reach = Literal["self_serve", "sales"]
type RevenueModel = Literal["subscription", "units"]  # M12b (26.1)
WEIGHT_TOLERANCE = 1e-9  # tunable-exempt: float tolerance when checking that weights sum to 1


def _sums_to_one(values: Iterable[float]) -> bool:
    return abs(sum(values) - 1) < WEIGHT_TOLERANCE


class AppealWeights(_Frozen):
    quality: float = Field(ge=0)
    price: float = Field(ge=0)
    brand: float = Field(ge=0)
    features: float = Field(ge=0)

    @model_validator(mode="after")
    def _check(self) -> AppealWeights:
        if not _sums_to_one((self.quality, self.price, self.brand, self.features)):
            raise ValueError("appeal weights must sum to 1")
        return self


class SegmentDef(_Frozen):
    key: str = Field(pattern=_KEY)
    label: str = Field(min_length=1)
    weights: AppealWeights
    outside_option: float = Field(gt=0)
    base_churn: float = Field(ge=0, le=1)
    adoption: float = Field(ge=0, le=1)
    reach: Reach


class MarketDef(_Frozen):
    segment: str
    addressable: float = Field(gt=0)  # D0: customers in January 2010
    reference_price_cents: int = Field(gt=0)
    hosting_cents: int = Field(ge=0)
    # M12a (22.3): capacity units (CU) each customer buys, in a capacity market only; M12b
    # (26.1): units each customer buys in a unit-sale market
    units_per_customer: float = Field(default=1.0, gt=0)
    # M12b (26.1): a unit-sale market's replacement cycle in months (base churn 1 / months)
    replacement_months: float | None = Field(default=None, gt=0)


class CategoryDef(_Frozen):
    key: str = Field(pattern=_KEY)
    label: str = Field(min_length=1)
    growth: float = Field(ge=0)
    features_at_start: float = Field(gt=0)
    features_per_month: float = Field(ge=0)
    scope: float = Field(gt=0)
    brand_constant: float = Field(gt=0)
    dev_weights: dict[str, float]
    markets: tuple[MarketDef, ...] = ()
    pseudo: bool = False  # M31 (44.1): `os`, built like a product but sold through devices
    launch_quality: float | None = Field(default=None, ge=0, le=SCORE_MAX)  # M8: compliance
    # M8 (18.6): annual growth from each listed year on, instead of `growth`
    growth_by_year: dict[int, float] | None = None
    # ADR-0024 (M50, 60.2): annual growth in each year before 2010, for a game begun then;
    # the loader requires every year from calendar.HISTORY_START_YEAR to 2009
    early_growth: dict[int, float] = Field(default_factory=dict)
    compute_indexed: bool = False  # M8: hosting x compute_index(year)
    capacity_market: bool = False  # M12a (22.3): sells spare data-centre capacity
    # M12b (26.1-26.3): `units` sells units once per customer in play (subscription: monthly)
    revenue_model: RevenueModel = "subscription"
    family: str | None = (
        None  # "chips" for the chip categories (one per chip type); M41 "medical"; M40 "space"
    )
    chip_type: str | None = None  # chips.types key a chip category's products are
    # segment -> categories whose demand growth this segment's demand follows (26.3)
    growth_follows: dict[str, tuple[str, ...]] | None = None
    assembly_market: bool = False  # M12b (26.2): sells spare assembly-plant capacity
    # M38 (49.1): a rival's cost of goods a unit is this share of its own price (cars' prices
    # differ too much for one hosting_cents); None = the market's hosting_cents
    rival_cost_share: float | None = Field(default=None, gt=0, lt=1)
    # M53 (62.1): the category's own price index by region (x the home region's), replacing the
    # regions table's for its prices and appeal (telecom ARPU differs far more than the table's
    # 0.35-1.0); None = the regions table's
    price_index: dict[str, float] | None = None

    @property
    def pharma(self) -> bool:
        """M42 (55.1): a pharmaceutical therapeutic area (pseudo: drugs are programmes)."""
        return self.family == "pharma"

    @property
    def medical(self) -> bool:
        """M41 (50.1): a medical-device sub-category (scheduled rivals only; regulated sales)."""
        return self.family == "medical"

    @property
    def space(self) -> bool:
        """M40 (56): launch, satellite broadband or Earth observation (scheduled rivals only;
        a line sells only with vehicles or satellites)."""
        return self.family == "space"

    @property
    def finance(self) -> bool:
        """M54 (64): banking, payments and insurance (scheduled rivals only; a bank line takes
        deposits only with a charter or a partner bank, an insurer writes only where licensed)."""
        return self.family == "finance"

    @property
    def media(self) -> bool:
        """M55 (65): video and music streaming, games and social networks (scheduled rivals only;
        a startup never enters them)."""
        return self.family == "media"

    @property
    def telecom(self) -> bool:
        """M53 (62): mobile, fixed broadband, wholesale and network equipment (scheduled rivals
        only; a service line sells only where its networks and spectrum reach)."""
        return self.family == "telecom"

    @property
    def sells_units(self) -> bool:
        return self.revenue_model == "units"

    def growth_in(self, year: int) -> float:
        """Annual demand growth in a calendar year: the latest growth_by_year entry at or
        before it, else `growth` (18.6); before 2010, `early_growth`'s (ADR-0024)."""
        if year < TURN_ZERO[0] and year in self.early_growth:
            return self.early_growth[year]
        if not self.growth_by_year:
            return self.growth
        key = latest_year(self.growth_by_year, year)  # M37: a sorted, cached lookup
        return self.growth if key is None else self.growth_by_year[key]

    @model_validator(mode="after")
    def _check(self) -> CategoryDef:
        if not self.markets and not self.pseudo:
            raise ValueError(f"category {self.key!r}: needs at least one market")
        if self.growth_by_year is not None and any(g < 0 for g in self.growth_by_year.values()):
            raise ValueError(f"category {self.key!r}: growth_by_year must be >= 0")
        if any(g <= -1 for g in self.early_growth.values()):
            raise ValueError(f"category {self.key!r}: early_growth must be above -1")
        if any(w < 0 for w in self.dev_weights.values()) or not _sums_to_one(
            self.dev_weights.values()
        ):
            raise ValueError(f"category {self.key!r}: dev_weights must be >= 0 and sum to 1")
        if self.sells_units and any(m.replacement_months is None for m in self.markets):
            raise ValueError(f"category {self.key!r}: unit-sale markets need replacement_months")
        if (self.family == "chips") != (self.chip_type is not None):
            raise ValueError(f"category {self.key!r}: a chip category needs family and chip_type")
        if self.growth_follows and set(self.growth_follows) - {m.segment for m in self.markets}:
            raise ValueError(f"category {self.key!r}: growth_follows names unknown segments")
        if dupes := _dupes([m.segment for m in self.markets]):
            raise ValueError(f"category {self.key!r}: segments listed twice {dupes}")
        return self

    @property
    def segment_keys(self) -> tuple[str, ...]:
        return tuple(m.segment for m in self.markets)

    def market(self, segment: str) -> MarketDef:
        for m in self.markets:
            if m.segment == segment:
                return m
        raise KeyError(segment)


class RegionMarketDef(_Frozen):
    """A region as a market (formulas.md 19.5, M9)."""

    region: str
    size: float = Field(gt=0)  # x the home region's D0
    price_index: float = Field(gt=0)  # x p_ref
    neighbour: str  # sellers working there count neighbour_sellers in sales-led segments


class CategoriesFile(_Frozen):
    segments: tuple[SegmentDef, ...] = Field(min_length=1)
    categories: tuple[CategoryDef, ...] = Field(min_length=1)
    regions: tuple[RegionMarketDef, ...] = ()  # M9 (19.5)


class IncumbentSegment(_Frozen):
    price_cents: int = Field(gt=0)
    share_bp: int = Field(ge=0, le=BP_DENOMINATOR)


class IncumbentProduct(_Frozen):
    name: str = Field(min_length=1, max_length=80)  # tunable-exempt: name column width
    category: str
    quality: float = Field(ge=0, le=SCORE_MAX)
    features: float = Field(ge=0, le=SCORE_MAX)
    brand: float = Field(ge=0, le=SCORE_MAX)
    segments: dict[str, IncumbentSegment] = Field(min_length=1)
    regions: tuple[str, ...] | None = None  # M9 (19.5): None = north_america and europe
    # M50 (ADR-0024, 60.2), read only by a game begun before 2010. `launched` (year, month):
    # the product went on sale after that start, so it joins then (with no customers before
    # 2010; with its share of the market from January 2010, as a 2010 game has it). None: on
    # sale before the earliest start. `early_scale` start year -> its customers in that
    # January over its January 2010 customers (its revenue then over 2010's); a year not
    # listed keeps its share of the smaller market.
    launched: tuple[int, int] | None = None
    early_scale: dict[int, float] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check_early(self) -> IncumbentProduct:
        if any(v <= 0 for v in self.early_scale.values()):
            raise ValueError(f"{self.name!r}: early_scale must be positive")
        return self


class IncumbentCompany(_Frozen):
    name: str = Field(min_length=1, max_length=80)  # tunable-exempt: name column width
    stage: int = Field(ge=0)
    # M72 (ruling 7): (year, month) the business the game models began (for a merger or a
    # spin-off, its earliest predecessor's). A game begun earlier founds it in that month
    # (tst.sim.rivals.arrivals); before it, it does not exist.
    founded: tuple[int, int]
    personality: str  # M5 (15.1): one of PERSONALITIES
    builder_skill: float = Field(ge=1, le=20)  # tunable-exempt: attribute scale; pool skill d
    target_margin_bp: int = Field(ge=0, lt=BP_DENOMINATOR)  # margin its pools are sized for
    cash_months: float = Field(ge=0)  # starting cash in months of revenue (15.1)
    # M42 (55.5): empty only for a pharma rival (its business is pharma.yaml's; loader check)
    products: tuple[IncumbentProduct, ...] = ()
    # M12b: named key people for this incumbent; None = rivals.key_people (15.1)
    key_people: int | None = Field(default=None, ge=1)
    # M14 (28.1): (year, month) the company is listed from, following history; None = private
    listed_from: tuple[int, int] | None = None
    # M50b (60.6): a company of the 2000 world only (Compaq, Sun, Nortel, ...): in a world begun
    # before 2008, never in a 2008 or 2010 game. Its products' share_bp are shares of the
    # world's first-month market (no early_scale).
    history_only: bool = False
    # M50c (60.10): a history_only company of the 1995 world only (Netscape): only in a world
    # begun before January of this year (2000), so a 2000 game is unchanged; None = every world
    # begun before 2008
    world_before: int | None = None
    # M50b (60.6): its real exit, (year, month): merged into `exit_into` (its customers move to
    # that company's product in the same category and segment), or closed when None
    exit: tuple[int, int] | None = None
    exit_into: str | None = None
    # M72 (ruling 7): {start year before 2010: the whole company's size then over January
    # 2010's, from its staff}. A game begun that January gives it at least that share of the
    # staff and cash its January 2010 revenue sizes (tst.sim.rivals.setup), as its modelled
    # line may not have been on sale yet (Oracle's hosted CRM in 2000). docs/v8-research/
    # m72-world-dossier.md lists each figure and its source.
    early_size: dict[int, float] = Field(default_factory=dict)

    @property
    def founded_turn(self) -> int:
        return ym_to_turn(*self.founded)

    @model_validator(mode="after")
    def _check_history(self) -> IncumbentCompany:
        if not 1 <= self.founded[1] <= MONTHS_PER_YEAR:
            raise ValueError(f"{self.name!r}: founded month must be 1-12")
        for year, ratio in self.early_size.items():
            if year not in START_YEARS or year >= TURN_ZERO[0] or ratio <= 0:
                raise ValueError(f"{self.name!r}: early_size {year}: {ratio} is not a start ratio")
        if (self.exit is not None or self.exit_into is not None) and not self.history_only:
            raise ValueError(f"{self.name!r}: only a history_only company has an exit")
        if self.exit_into is not None and self.exit is None:
            raise ValueError(f"{self.name!r}: exit_into needs an exit month")
        if self.world_before is not None and not self.history_only:
            raise ValueError(f"{self.name!r}: only a history_only company has world_before")
        if self.world_before is not None and self.world_before not in START_YEARS:
            raise ValueError(f"{self.name!r}: world_before {self.world_before} is not a start year")
        return self


def on_sale_at_start(company: IncumbentCompany, product: IncumbentProduct, year: int) -> bool:
    """The product is on sale with its share in the first month of a game begun in January of
    `year` (M50c, 60.10; tst.sim.products.setup's rules: history_only companies before 2008,
    world_before, and launches after the start, which join with no customers)."""
    start = ym_to_turn(year, 1)
    if company.history_only and year >= START_2008:
        return False
    if company.world_before is not None and year >= company.world_before:
        return False
    if company.founded_turn > start:  # M72 (ruling 7): founded later, so not yet in the world
        return False
    if product.launched is None:
        return True
    return min(ym_to_turn(*product.launched), 0) <= start


DEFAULT_INCUMBENT_REGIONS = ("north_america", "europe")  # 19.5: v1 incumbents' regions


def incumbent_regions(product: IncumbentProduct) -> tuple[str, ...]:
    """The regions an incumbent product starts in (19.5)."""
    return product.regions if product.regions is not None else DEFAULT_INCUMBENT_REGIONS


class IncumbentsFile(_Frozen):
    companies: tuple[IncumbentCompany, ...]


class InvestorFirm(_Frozen):
    """One firm in investors.yaml (formulas.md 14.5). `text_key` of its key is its RNG key
    (M67r-A; it was its list index)."""

    key: str = Field(pattern=_KEY)
    name: str = Field(min_length=1, max_length=80)  # tunable-exempt: name column width
    series: tuple[Series, ...] = Field(min_length=1)
    check_min_cents: int = Field(gt=0)
    check_max_cents: int = Field(gt=0)
    bias: float = Field(gt=0)
    response: float = Field(ge=0, le=1)
    patience: float
    from_year: int | None = None  # M10 (20.2): the first year it answers; None = always
    # M72 (ruling 7): (year, month) the firm (or the fund the game models) began; it answers
    # no round before that month, in any start year
    founded: tuple[int, int]
    # M72: the last year the game's sample of the market lists the firm (none = no limit): the
    # 1995-2003 firms stand for that era's seed and early market until the 2010 sample's firms
    # are founded, so the 2010 sample, which earlier milestones balanced, is unchanged
    until_year: int | None = None

    @model_validator(mode="after")
    def _check(self) -> InvestorFirm:
        if self.check_min_cents > self.check_max_cents:
            raise ValueError(f"{self.key}: check_min_cents exceeds check_max_cents")
        if not 1 <= self.founded[1] <= MONTHS_PER_YEAR:
            raise ValueError(f"{self.key}: founded month must be 1-12")
        return self

    def answers_in(self, turn: int) -> bool:
        """The firm exists and answers rounds this month (its founding; M10's from_year)."""
        year = turn_to_ym(turn)[0]
        if self.from_year is not None and year < self.from_year:
            return False
        if self.until_year is not None and year > self.until_year:
            return False
        return ym_to_turn(*self.founded) <= turn


type Instrument = Literal["venture_debt", "bank_loan", "unit_loan"]  # M78: unit_loan (72.5)
INSTRUMENTS: tuple[Instrument, ...] = ("venture_debt", "bank_loan", "unit_loan")


class Lender(_Frozen):
    """A lender in investors.yaml (M10, formulas.md 20.3). The first lender offering the
    instrument in the year signs; nothing is drawn."""

    key: str = Field(pattern=_KEY)
    name: str = Field(min_length=1, max_length=80)  # tunable-exempt: name column width
    instrument: Instrument
    from_year: int | None = None
    until_year: int | None = None

    def offers(self, instrument: str, year: int) -> bool:
        return (
            self.instrument == instrument
            and (self.from_year is None or year >= self.from_year)
            and (self.until_year is None or year <= self.until_year)
        )


class InvestorsFile(_Frozen):
    firms: tuple[InvestorFirm, ...] = Field(min_length=1)
    lenders: tuple[Lender, ...] = ()  # M10


MONTHLY = 12  # tunable-exempt: months in a year, for the monthly history lists


def _months(value: float | tuple[float, ...]) -> tuple[float, ...]:
    return value if isinstance(value, tuple) else (value,)


class WageHistory(_Frozen):
    """macro_history.yaml `wages` (M72, review 12 item 23): each role family's median wage by
    anchor year over 2010's (2010 = 1.0), linear between anchors; after the last anchor the
    economy moves it (tst/sim/wages.py)."""

    families: dict[str, tuple[str, ...]]  # family -> roles.yaml keys
    index: dict[str, dict[int, float]]  # family -> anchor year -> index

    @model_validator(mode="after")
    def _check(self) -> WageHistory:
        if sorted(self.families) != sorted(self.index):
            raise ValueError("wages: every family needs an index and every index a family")
        roles = [r for keys in self.families.values() for r in keys]
        if len(roles) != len(set(roles)):
            raise ValueError("wages: a role is in more than one family")
        for family, table in self.index.items():
            if table.get(TURN_ZERO[0]) != 1.0:
                raise ValueError(f"wages.index.{family}: 2010 must be 1.0 (the bands' year)")
            if any(v <= 0 for v in table.values()):
                raise ValueError(f"wages.index.{family}: values must be positive")
        return self

    def family_of(self, role: str) -> str | None:
        return next((f for f, keys in self.families.items() if role in keys), None)


class MacroHistory(_Frozen):
    """macro_history.yaml (M10, formulas.md 20.1): the base rate and consumer confidence by
    month and the venture climate by year, from `first_year` through the last year listed.
    The AI compute index's history is compute_index.yaml (18.6)."""

    first_year: int
    confidence_base_years: tuple[int, int]
    # a year's multiplier, or (M50, ADR-0024) twelve monthly ones for the crisis years
    climate: dict[int, float | tuple[float, ...]]
    base_rate: dict[int, tuple[float, ...]]
    confidence: dict[int, tuple[float, ...]]
    # M43a (54.1): region -> listed year -> nominal GDP, trillions of dollars
    gdp: dict[str, dict[int, float]] = Field(default_factory=dict)
    # M50b (60.5): months the IPO window was shut, ("YYYY-MM", "YYYY-MM") inclusive; each ends
    # before 2008 (the loader's check), so a 2008 or 2010 game never meets one
    ipo_closed: tuple[tuple[str, str], ...] = ()
    # M72 (review 12 item 23): wage history by role family
    wages: WageHistory | None = None

    def ipo_closed_at(self, year: int, month: int) -> tuple[str, str] | None:
        """The shut window holding this month, if any (M50b)."""
        key = f"{year:04d}-{month:02d}"
        return next((w for w in self.ipo_closed if w[0] <= key <= w[1]), None)

    @model_validator(mode="after")
    def _check(self) -> MacroHistory:
        if any(not a <= b < "2008-01" for a, b in self.ipo_closed):
            raise ValueError("ipo_closed windows run forwards and end before 2008-01")
        if any(v <= 0 for t in self.gdp.values() for v in t.values()) or any(
            not t for t in self.gdp.values()
        ):
            raise ValueError("gdp must list positive values for at least one year a region")
        years = list(range(self.first_year, self.last_year + 1))
        for name, table in (
            ("climate", self.climate),
            ("base_rate", self.base_rate),
            ("confidence", self.confidence),
        ):
            if sorted(table) != years:
                raise ValueError(f"{name} must list every year {years[0]}-{years[-1]}")
        for name, monthly in (("base_rate", self.base_rate), ("confidence", self.confidence)):
            if any(len(v) != MONTHLY for v in monthly.values()):
                raise ValueError(f"{name} needs 12 monthly values a year")
        if any(isinstance(v, tuple) and len(v) != MONTHLY for v in self.climate.values()):
            raise ValueError("a monthly climate year needs 12 values")
        if any(x <= 0 for v in self.climate.values() for x in _months(v)) or any(
            x <= 0 for v in self.confidence.values() for x in v
        ):
            raise ValueError("climate and confidence must be positive")
        if any(x < 0 for v in self.base_rate.values() for x in v):
            raise ValueError("base_rate must not be negative")
        lo, hi = self.confidence_base_years
        if not self.first_year <= lo <= hi <= self.last_year:
            raise ValueError("confidence_base_years must lie inside the history")
        return self

    @property
    def last_year(self) -> int:
        return max(self.climate)

    def climate_at(self, year: int, month: int) -> float:
        """The venture climate in a month: the year's value, or its month's (M50)."""
        v = self.climate[year]
        return v[month - 1] if isinstance(v, tuple) else v

    @property
    def confidence_base(self) -> float:
        """The raw confidence average over the base years (rescaled to 100)."""
        lo, hi = self.confidence_base_years
        values = [x for y in range(lo, hi + 1) for x in self.confidence[y]]
        # money-exact: ratio: `value` is a score or attribute here, not money
        return sum(values) / len(values)


class ComputeIndexFile(_Frozen):
    """AI compute price index by calendar year (formulas.md 18.6): `base` in `base_year`,
    then each year's multiplier on the year before (`changes`, else `default_change`)."""

    base_year: int
    base: float = Field(gt=0)
    default_change: float = Field(gt=0)
    changes: dict[int, float]

    @model_validator(mode="after")
    def _check(self) -> ComputeIndexFile:
        if any(v <= 0 for v in self.changes.values()):
            raise ValueError("compute_index changes must be positive")
        if any(y <= self.base_year for y in self.changes):
            raise ValueError("compute_index changes must be after base_year")
        return self

    def of(self, year: int) -> float:
        """The index in `year`; before `base_year` (M50, ADR-0024) the base divided back by
        each later year's change, so 2008 and 2009 continue the fall at default_change."""
        if year < self.base_year:
            value = self.base
            for y in range(year + 1, self.base_year + 1):
                value /= self.changes.get(y, self.default_change)
            return value
        value = self.base
        for y in range(self.base_year + 1, year + 1):
            value *= self.changes.get(y, self.default_change)
        return value


class EntrantDef(_Frozen):
    """A named rival startup founded in its real month (formulas.md 18.7)."""

    name: str = Field(min_length=1, max_length=80)  # tunable-exempt: name column width
    year: int
    month: int = Field(ge=1, le=12)  # tunable-exempt: calendar months
    personality: str
    cash_cents: int = Field(gt=0)
    staff: int = Field(ge=1)  # people, the founder included
    category: str
    segments: tuple[str, ...] = Field(min_length=1)
    listed_from: tuple[int, int] | None = None  # M14 (28.1): as IncumbentCompany's
    region: str | None = None  # M23a: the region it sells in first (default North America)
    # M23a: an established group's new unit launches at its founding with this quality (0-100)
    # and the category's starting features, instead of building from scratch
    quality: float | None = Field(default=None, ge=0, le=100)  # tunable-exempt: quality scale
    # M50 (ADR-0024, 60.2): (year, month) its real founding, when that is before `year`/`month`
    # (Square: February 2009); a game begun before it founds it then instead
    early: tuple[int, int] | None = None


class EntrantsFile(_Frozen):
    entrants: tuple[EntrantDef, ...] = ()


class InboxTemplate(_Frozen):
    title: str = Field(min_length=1)
    body: str = Field(min_length=1)


class InboxTemplatesFile(_Frozen):
    templates: dict[str, InboxTemplate]


# Template keys the engine emits (M1b). The loader fails if any is missing.
INBOX_TEMPLATE_KEYS = (
    "candidates_arrived",
    "offer_accepted",
    "offer_declined",
    "resigned",
    "retired",
    "employee_left",
    "fired",
    "culture_carrier_left",
    "tag_revealed",
    # "out_of_cash" (M1-M3) is no longer emitted: M4's "insolvent" replaces it (14.7).
    # M2a
    "unit_leader_left",
    "plan_paused",
    "plan_filled",
    "plan_activity",
    # M3a
    "product_launched",
    "first_customer",
    "arr_milestone",
    "sales_capacity_limited",
    "product_rotting",
    "product_understaffed",  # M10b (23.4): builders, but too few to hold quality
    "choices_month",  # M10b (23.2): the month's event choices and modifiers
    "retained",  # M10b (23.3): a counter-offer kept someone
    "exec_report",  # M10c (24.3)
    "exec_decisions",  # M10c (24.1)
    "exec_proposal",  # M10c (24.1)
    "exec_pitch",  # M13b (27.1)
    "pitch_went_ahead",  # M13b (27.1)
    "deal_update",  # M14 (28)
    "rival_acquired",  # M14 (28.6)
    "rankings_published",  # M15b (30.4)
    "rival_story",  # M15b addendum 12
    "founded_again",  # M15b addendum 10
    "exit_sale",  # M14 (28.6)
    "era_report",  # M13b (27.3)
    # M4a (formulas.md 14)
    "safe_filled",
    "safe_declined",
    "term_sheets_arrived",
    "no_term_sheets",
    "round_lapsed",
    "round_closed",
    "board_meeting",
    "board_warning",
    "board_year_set",  # M77 (71.1)
    "board_line_near",  # M77 (71.2)
    "release_fee_met",  # M77 (71.4)
    "release_fee_refused",  # M77 (71.4)
    "loyalty_bonus_paid",  # M77 (71.4)
    "noncompete_starts",  # M77 (71.4)
    "board_request_made",  # M77 (71.3)
    "board_request_accepted",  # M77 (71.3)
    "board_request_softened",  # M77 (71.3)
    "board_request_stands",  # M77 (71.3)
    "board_request_dropped",  # M77 (71.3)
    "board_request_refused",  # M77 (71.3)
    "board_request_kept",  # M77 (71.3)
    "board_request_missed",  # M77 (71.3)
    "board_request_lapsed",  # M77 (71.3)
    "board_ask_yes",  # M77 (71.3)
    "board_ask_no",  # M77 (71.3)
    "founder_removed",
    "board_seat_empty",  # M4c: name a nominee to the empty common seat
    "nominee_left",  # M4c: the nominee left the company
    "rival_failed",  # M5: a rival went bankrupt (15.1); shown via market news, not the inbox
    "market_news",  # M5: the month's rival moves (15.5)
    "rival_approach",  # M5: a rival approached one of the player's people (15.6)
    "poach_accepted",  # M5: the employee took the rival's offer (15.6)
    "poach_declined",  # M5: the employee stayed (15.6)
    "insolvent",
    "runway_warning",  # M78 (72.5): short of cash beside a profitable unit
    "runway_last",
    "unit_dividend",
    "bank_stake_sold",
    "unit_sold",
    "bridge_offered",
    "bridge_lapsed",
    "bridge_funded",
    "bankrupt",
    "stage_from_funding",
    # M8 (formulas.md 18)
    "division_created",
    "exec_appointed",
    "exec_removed",
    "exec_left",
    # M10 (formulas.md 20.3)
    "loan_signed",
    "loan_repaid",
    "covenant_breached",
    "loan_called",
    "office_leased",  # M9
    "office_closed",
    "region_launched",
    "region_live",
    "facility_ordered",  # M12a (formulas.md 22)
    "facility_live",
    "facility_sold",
    "contract_signed",
    "contract_settled",
    "cloud_started",
    "outage_hit",
    "era_arrived",  # M11 (21.4, 21.5)
    "history_era_arrived",  # M50b (60.5): a history era opened its categories
    "license_in",
    "license_out",
    "research_leak",
    "promise_made",  # M14b (29.2)
    "promise_kept",
    "promise_broken",
    "rival_statement",  # M14b (29.4)
    "replace_started",  # M14b (29.5)
    "raise_request",  # M63 (68.3)
    "person_promise_kept",  # M63 (68.5)
    "person_promise_broken",
    "promise_broken_reaction",
    "area_returned",  # M76 (70)
    "deputy_stepped_up",
    "area_kept",
    "area_stalled",
    "key_people_leaving",
    "headcount_falling",
    "launch_ready",
)


def _dupes(keys: list[str]) -> list[str]:
    return sorted({k for k in keys if keys.count(k) > 1})


class GameData(_Frozen):
    accounts: tuple[Account, ...]
    personal_accounts: tuple[Account, ...] = ()  # M24 (32.2): the founder's own book
    scenarios: tuple[Scenario, ...]
    historical: tuple[HistoricalScenario, ...] = ()  # M15b (30.3): scenarios.yaml's historical
    # M65: tutorial.yaml's chapters, keyed "tutorial/<key>" (never listed with `historical`)
    tutorial: tuple[TutorialChapter, ...] = ()
    tutorial_graduate: TutorialAchievement | None = None
    skills: tuple[SkillDef, ...]
    personality: tuple[TraitDef, ...]
    hidden: tuple[HiddenTraitDef, ...]
    work_styles: tuple[TraitDef, ...]
    interests: tuple[TraitDef, ...]
    regions: tuple[Region, ...]
    roles: tuple[Role, ...]
    tags: tuple[Tag, ...]
    backgrounds: tuple[Background, ...]
    personality_presets: tuple[PersonalityPreset, ...]
    names: dict[str, NamePool]
    inbox_templates: dict[str, InboxTemplate]
    segments: tuple[SegmentDef, ...]
    categories: tuple[CategoryDef, ...]
    incumbents: tuple[IncumbentCompany, ...]
    # M31 (44.1): pseudo-categories (`os`), kept out of `categories` so markets, rivals and
    # every per-category loop never see them; `category()` still finds them.
    pseudo_categories: tuple[CategoryDef, ...] = ()
    investors: tuple[InvestorFirm, ...] = ()  # M4
    lenders: tuple[Lender, ...] = ()  # M10 (20.3)
    macro_history: MacroHistory | None = None  # M10 (20.1); replaces M4's climate.yaml
    startup_names: tuple[str, ...] = ()  # M5: rival startup names (names.yaml companies)
    event_templates: tuple[EventTemplate, ...] = ()  # M6: events/*.yaml (formulas.md 16.4)
    compute_index: ComputeIndexFile = ComputeIndexFile(
        base_year=2010,  # tunable-exempt: empty default index
        base=1.0,
        default_change=1.0,
        changes={},
    )  # M8 (18.6)
    entrants: tuple[EntrantDef, ...] = ()  # M8 (18.7)
    cities: tuple[CityDef, ...] = ()  # M9 (19.1)
    region_growth: dict[str, float] = Field(default_factory=dict)  # M9 (19.5)
    home_city_region: dict[str, str] = Field(default_factory=dict)  # M9: regions without a city
    region_markets: tuple[RegionMarketDef, ...] = ()  # M9 (19.5), categories.yaml regions
    components: ComponentsHistoryFile | None = None  # M12a (22.4): market goods' history
    tech: TechFrontierFile | None = None  # M11 (21.1-21.3): None = no research domains
    eras: ErasFile = ErasFile()  # M11 (21.4)
    banks: tuple[Bank, ...] = ()  # M13 (25.2): lead underwriters
    voices: tuple[Voice, ...] = ()  # M13b (27.2): executives' report voices
    commodities: CommoditiesFile | None = None  # M17 (33.1): the twelve commodity goods
    commodity_history: CommoditiesHistoryFile | None = None  # M17 (33.1): their prices
    power_history: PowerHistoryFile | None = None  # M17 (33.5): power by region
    suppliers: SuppliersFile | None = None  # M17 (33.4): offtake counterparties
    geology: GeologyFile | None = None  # M18 (34.1): regions' geology; None = no exploration
    nationalization: NationalizationHistory | None = None  # M19 (35.4): to December 2025
    nodes: NodesFile | None = None  # M21 (38.1, 38.3): process nodes and rival foundries
    # M22 (39): countries and blocs, export controls and tariffs; None = no geopolitics
    countries: CountriesFile | None = None
    # M38: countries.yaml's plain data (no blocs), kept when geopolitics is off (geopolitics/config)
    places: PlacesFile | None = None
    controls: ExportControlsFile | None = None
    tariffs: TariffsFile | None = None
    chain_companies: ChainCompaniesFile | None = None  # M28 (41.1); None = no living world
    platforms: PlatformsFile | None = None  # M31 (44); None = no platforms
    power: PowerFile | None = None  # M32 (46); None = no plants, contracts or producers
    regulation: RegulationFile | None = None  # M34 (48); None = no regulation
    equipment: EquipmentFile | None = None  # M33 (47); None = M21's EUV tools good
    vehicles: VehiclesFile | None = None  # M38 (49); None = no vehicles market's history
    medical: MedicalFile | None = None  # M41 (50); None = no medical rules
    robotics: RoboticsFile | None = None  # M39 (53); None = no robotics markets' history
    pharma: PharmaFile | None = None  # M42 (55); None = no pharmaceuticals
    space: SpaceFile | None = None  # M40 (56); None = no space markets' history
    telecom: TelecomFile | None = None  # M53 (62); None = no telecom markets' history
    finserv: FinservFile | None = None  # M54 (64.1-64.3); None = no financial services' history
    fx: FxFile | None = None  # M54 (64.4); None = every region's index is 1 (no translation)
    media: MediaFile | None = None  # M55 (65); None = no media markets' history
    rivals: RivalsFile | None = None  # M62 (67); None = every rival by its personality's default
    government: GovernmentFile | None = None  # M44 (57); None = governments buy nothing
    universities: UniversitiesFile | None = None  # M70 (69.5); None = no universities
    noncompete: NoncompeteFile | None = None  # M77 (71.4); None = none is enforceable

    def bank(self, key: str) -> Bank:
        for bank in self.banks:
            if bank.key == key:
                return bank
        raise KeyError(key)

    def event_template(self, template_id: str) -> EventTemplate:
        for template in self.event_templates:
            if template.id == template_id:
                return template
        raise KeyError(template_id)

    @model_validator(mode="after")
    def _check_references(self) -> GameData:
        problems: list[str] = []

        for label, keys in (
            ("accounts.yaml codes", [a.code for a in self.accounts]),
            ("scenarios.yaml ids", [s.id for s in self.scenarios]),
            ("skills.yaml keys", self.skill_keys),
            ("personality.yaml keys", self.personality_keys + self.hidden_keys),
            ("work style keys", self.work_style_keys),
            ("interests.yaml keys", self.interest_keys),
            ("regions.yaml keys", self.region_keys),
            ("roles.yaml keys", [r.key for r in self.roles]),
            ("tags.yaml keys", [t.key for t in self.tags]),
            ("backgrounds.yaml keys", [b.key for b in self.backgrounds]),
            ("personality preset keys", [p.key for p in self.personality_presets]),
            ("categories.yaml segment keys", [s.key for s in self.segments]),
            ("categories.yaml category keys", [c.key for c in self.categories]),
            ("incumbents.yaml company names", [c.name for c in self.incumbents]),
            ("investors.yaml firm keys", [f.key for f in self.investors]),
        ):
            if dupes := _dupes(keys):
                problems.append(f"duplicate {label}: {dupes}")

        equity = {a.code for a in self.accounts if a.type == "equity"}
        for scenario in self.scenarios:
            if scenario.starting_equity_account not in equity:
                problems.append(
                    f"scenario {scenario.id!r}: starting_equity_account "
                    f"{scenario.starting_equity_account!r} is not an equity account"
                )

        skills = set(self.skill_keys)
        traits = set(self.personality_keys)
        styles = set(self.work_style_keys)
        interests = set(self.interest_keys)

        def unknown(where: str, keys: Iterable[str], known: set[str], kind: str) -> None:
            missing = sorted(set(keys) - known)
            if missing:
                problems.append(f"{where}: unknown {kind} {missing}")

        for role in self.roles:
            where = f"roles.yaml {role.key!r}"
            unknown(where, role.primary + role.secondary, skills, "skills")
            unknown(where, [role.work_style], styles, "work style")
            if set(role.work_style_weights) != styles:
                problems.append(f"{where}: work_style_weights must cover {sorted(styles)}")
            if set(role.interest_weights) != interests:
                problems.append(f"{where}: interest_weights must cover {sorted(interests)}")

        tag_keys = {t.key for t in self.tags}
        excludes = {t.key: set(t.excludes) for t in self.tags}
        for tag in self.tags:
            where = f"tags.yaml {tag.key!r}"
            unknown(where, [c.attr for c in tag.boost.when], traits, "personality traits")
            unknown(where, tag.excludes, tag_keys, "tags")
            if tag.key in tag.excludes:
                problems.append(f"{where}: excludes itself")
            for other in tag.excludes:
                if other in excludes and tag.key not in excludes[other]:
                    problems.append(
                        f"tags.yaml: {tag.key!r} excludes {other!r} but not the other way round"
                    )

        for bg in self.backgrounds:
            where = f"backgrounds.yaml {bg.key!r}"
            unknown(where, bg.bonuses, skills, "skills")
            unknown(where, bg.default_allocation, skills, "skills")
        for preset in self.personality_presets:
            if set(preset.values) != traits:
                problems.append(
                    f"backgrounds.yaml preset {preset.key!r}: values must cover {sorted(traits)}"
                )

        if set(self.names) != set(self.region_keys):
            problems.append(f"names.yaml: regions must be exactly {sorted(self.region_keys)}")

        segment_keys = {s.key for s in self.segments}
        categories = {c.key: c for c in self.categories}
        for cat in self.categories:
            where = f"categories.yaml {cat.key!r}"
            unknown(where, cat.dev_weights, skills, "skills")
            unknown(where, cat.segment_keys, segment_keys, "segments")
        shares: dict[tuple[int, str, str, str], int] = {}
        for company in self.incumbents:
            for product in company.products:
                where = f"incumbents.yaml {company.name!r} {product.name!r}"
                found = categories.get(product.category)
                if found is None:
                    problems.append(f"{where}: unknown category {product.category!r}")
                    continue
                unknown(where, product.segments, set(found.segment_keys), "segments")
                regions = incumbent_regions(product)
                unknown(where, regions, set(self.region_keys), "regions")
                # M50c (60.10): summed per start year over the products a game begun then
                # starts with (a later launch joins with no customers)
                for year in START_YEARS:
                    if not on_sale_at_start(company, product, year):
                        continue
                    for region in regions:
                        for seg, value in product.segments.items():
                            key = (year, product.category, seg, region)
                            shares[key] = shares.get(key, 0) + value.share_bp
        for (year, cat_key, seg, region), total in sorted(shares.items()):
            if total > BP_DENOMINATOR:
                problems.append(
                    f"incumbents.yaml: starting shares in {cat_key}/{seg} ({region}) exceed"
                    f" 100% in a {year} game"
                )
        problems += self._geo_problems(skills)

        names = {c.name for c in self.incumbents}
        for entrant in self.entrants:  # M8 (18.7)
            where = f"entrants.yaml {entrant.name!r}"
            if entrant.name in names or entrant.name in self.startup_names:
                problems.append(f"{where}: name is taken")
            names.add(entrant.name)
            if entrant.personality not in PERSONALITIES:
                problems.append(f"{where}: unknown personality {entrant.personality!r}")
            found = categories.get(entrant.category)
            if found is None:
                problems.append(f"{where}: unknown category {entrant.category!r}")
                continue
            unknown(where, entrant.segments, set(found.segment_keys), "segments")
        for company in self.incumbents:
            if company.personality not in PERSONALITIES:
                problems.append(f"incumbents.yaml {company.name!r}: unknown personality")

        firm_keys = {f.key for f in self.investors}
        for scenario in self.scenarios:
            seed = scenario.cap_table.seed
            if seed is not None and seed.lead not in firm_keys:
                problems.append(
                    f"scenarios.yaml {scenario.id!r}: seed lead {seed.lead!r} "
                    "is not in investors.yaml"
                )

        missing = sorted(set(INBOX_TEMPLATE_KEYS) - set(self.inbox_templates))
        if missing:
            problems.append(f"inbox_templates.yaml: missing templates {missing}")

        if problems:
            raise ValueError("; ".join(problems))
        return self

    def _geo_problems(self, skills: set[str]) -> list[str]:
        """M9: cities, regional growth and regional markets (formulas.md 19.1, 19.5)."""
        problems: list[str] = []
        if not self.cities:
            return problems
        regions = set(self.region_keys)
        groups = {s.group for s in self.skills}
        if dupes := _dupes([c.key for c in self.cities]):
            problems.append(f"duplicate cities.yaml keys: {dupes}")
        for city in self.cities:
            where = f"cities.yaml {city.key!r}"
            if city.region not in regions:
                problems.append(f"{where}: unknown region {city.region!r}")
            bad = sorted(set(city.talent) - groups - skills)
            if bad:
                problems.append(f"{where}: unknown talent keys {bad}")
        if set(self.region_growth) != regions:
            problems.append(f"cities.yaml: region_growth must cover exactly {sorted(regions)}")
        gdp = self.macro_history.gdp if self.macro_history else {}
        if gdp and set(gdp) != regions:  # M43a (54.1)
            problems.append(f"macro_history.yaml: gdp must cover exactly {sorted(regions)}")
        with_city = {c.region for c in self.cities}
        for region in sorted(regions - with_city):
            if self.home_city_region.get(region) not in with_city:
                problems.append(
                    f"cities.yaml: region {region!r} has no city and no home_city_region"
                )
        if [m.region for m in self.region_markets] != self.region_keys:
            problems.append("categories.yaml: regions must list every region in regions.yaml order")
        for m in self.region_markets:
            if m.neighbour not in regions or m.neighbour == m.region:
                problems.append(f"categories.yaml region {m.region!r}: bad neighbour")
        return problems

    # --- Lookups -------------------------------------------------------------------------

    def city(self, key: str) -> CityDef:
        for city in self.cities:
            if city.key == key:
                return city
        raise KeyError(key)

    def has_city(self, key: str) -> bool:
        return any(c.key == key for c in self.cities)

    def region_city(self, region: str) -> str:
        """The first city of a region (19.1): v1 people's home city; a region without a
        city uses its home_city_region's first city."""
        region = self.home_city_region.get(region, region)
        for city in self.cities:
            if city.region == region:
                return city.key
        raise KeyError(region)

    def region_index(self, key: str) -> int:
        """Position in regions.yaml: the third part of a regional `market` key (19.5)."""
        return self.region_keys.index(key)

    def region_market(self, region: str) -> RegionMarketDef:
        for m in self.region_markets:
            if m.region == region:
                return m
        raise KeyError(region)

    @property
    def skill_keys(self) -> list[str]:
        return [s.key for s in self.skills]

    @property
    def personality_keys(self) -> list[str]:
        return [t.key for t in self.personality]

    @property
    def hidden_keys(self) -> list[str]:
        return [t.key for t in self.hidden]

    @property
    def work_style_keys(self) -> list[str]:
        return [t.key for t in self.work_styles]

    @property
    def interest_keys(self) -> list[str]:
        return [t.key for t in self.interests]

    @property
    def region_keys(self) -> list[str]:
        return [r.key for r in self.regions]

    def historical_scenario(self, key: str) -> HistoricalScenario | None:
        if key.startswith(TUTORIAL_PREFIX):  # M65: a tutorial chapter is played as a scenario
            return self.tutorial_chapter(key)
        return next((h for h in self.historical if h.key == key), None)

    def tutorial_chapter(self, key: str) -> TutorialChapter | None:
        """M65: a chapter by its "tutorial/<key>" key."""
        return next((c for c in self.tutorial if c.key == key), None)

    def scenario(self, scenario_id: str) -> Scenario | None:
        for scenario in self.scenarios:
            if scenario.id == scenario_id:
                return scenario
        return None

    def account_codes(self) -> frozenset[str]:
        return frozenset(a.code for a in self.accounts)

    def role(self, key: str) -> Role:
        for role in self.roles:
            if role.key == key:
                return role
        raise KeyError(key)

    def region(self, key: str) -> Region:
        for region in self.regions:
            if region.key == key:
                return region
        raise KeyError(key)

    def background(self, key: str) -> Background | None:
        for bg in self.backgrounds:
            if bg.key == key:
                return bg
        return None

    def firm(self, key: str) -> InvestorFirm:
        for firm in self.investors:
            if firm.key == key:
                return firm
        raise KeyError(key)

    def firm_index(self, key: str) -> int:
        """The firm's position in investors.yaml: its key in the finance stream (ADR-0018)."""
        for i, firm in enumerate(self.investors):
            if firm.key == key:
                return i
        raise KeyError(key)

    def category(self, key: str) -> CategoryDef:
        for cat in self.categories:
            if cat.key == key:
                return cat
        for cat in self.pseudo_categories:  # M31 (44.1)
            if cat.key == key:
                return cat
        raise KeyError(key)

    def segment(self, key: str) -> SegmentDef:
        for seg in self.segments:
            if seg.key == key:
                return seg
        raise KeyError(key)

    def category_index(self, key: str) -> int:
        """Position in categories.yaml: the first part of the `market` stream key (ADR-0017)."""
        return [c.key for c in self.categories].index(key)

    def segment_index(self, key: str) -> int:
        """Position in the categories.yaml segments: the second part of the `market` key."""
        return [s.key for s in self.segments].index(key)

    def preset(self, key: str) -> PersonalityPreset | None:
        for preset in self.personality_presets:
            if preset.key == key:
                return preset
        return None
