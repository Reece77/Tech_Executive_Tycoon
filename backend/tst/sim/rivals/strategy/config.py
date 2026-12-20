"""Schemas for M62's data and tunables (ADR-0008, docs/formulas.md 67): `rivals.yaml` (the
archetypes' lever weights and the real companies' 2010 strategies, sourced) and the
`strategy.*` and `relations.*` keys of balance.yaml. Model definitions only."""

from __future__ import annotations

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from tst.sim.facilities.config import Range

type Archetype = Literal[
    "cost_leader",
    "premium_innovator",
    "fast_follower",
    "consolidator",
    "vertical_integrator",
    "platform_builder",
    "harvester",
]
ARCHETYPES: Final[tuple[Archetype, ...]] = (
    "cost_leader",
    "premium_innovator",
    "fast_follower",
    "consolidator",
    "vertical_integrator",
    "platform_builder",
    "harvester",
)
type FoundsIn = Literal["hot", "empty", "any"]
PERSONALITIES: Final = ("aggressive", "fast_follower", "premium", "cost_leader")  # 15.1
ACTION_KEYS: Final = (  # 15.3's actions an archetype weights in `actions` (entering is `entry`'s,
    # brand pushes `marketing`'s, poaching `poach_appetite`'s)
    "price_cut",
    "price_rise",
    "feature_push",
    "quality_push",
    "cut_costs",
)


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


# --- rivals.yaml ------------------------------------------------------------------------------


class ArchetypeDef(_Frozen):
    """One archetype's lever weights (67.1)."""

    label: str
    price_factor: float = Field(gt=0)  # x the segment's reference price it aims at
    actions: dict[str, float] = Field(default_factory=dict)  # x the personality's 15.3 weight
    research: float = Field(ge=0)  # x rnd.rival.weights (21.6)
    entry: float = Field(ge=0)  # x enter_segment's and enter_region's weight
    acquisition: float = Field(ge=0)  # x mna.rival_rate (28.6)
    capex: float = Field(ge=0)  # x a push's builder pool growth
    marketing: float = Field(ge=0)  # x the brand push's weight
    poach_appetite: float = Field(ge=0)  # x the poach action's weight; read by M63
    price_war: float = Field(ge=0, le=1)  # a month, once the trigger holds (67.4)
    copy_: float = Field(ge=0, le=1, alias="copy")
    buy_threat: float = Field(ge=0, le=1)
    founds_in: FoundsIn

    @model_validator(mode="after")
    def _check(self) -> ArchetypeDef:
        if bad := sorted(set(self.actions) - set(ACTION_KEYS)):
            raise ValueError(f"unknown actions {bad}")
        return self

    def action(self, key: str) -> float:
        return self.actions.get(key, 1.0)


class CompanyStrategyDef(_Frozen):
    """A real company's 2010 strategy, with its source (67.1)."""

    strategy: Archetype
    tag: Literal["R", "A", "S", "D"]
    source: str = Field(min_length=1)


class RivalsFile(_Frozen):
    """rivals.yaml (M62, formulas.md 67)."""

    archetypes: dict[Archetype, ArchetypeDef]
    default_by_personality: dict[str, Archetype]
    affinity: dict[str, dict[Archetype, float]]
    companies: dict[str, CompanyStrategyDef]

    @model_validator(mode="after")
    def _check(self) -> RivalsFile:
        if sorted(self.archetypes) != sorted(ARCHETYPES):
            raise ValueError(f"archetypes must be exactly {list(ARCHETYPES)}")
        for table in ("default_by_personality", "affinity"):
            if sorted(getattr(self, table)) != sorted(PERSONALITIES):
                raise ValueError(f"{table} must name exactly {list(PERSONALITIES)}")
        for personality, weights in self.affinity.items():
            if sum(weights.values()) <= 0:
                raise ValueError(f"affinity of {personality} has no positive weight")
        return self

    def archetype(self, key: str) -> ArchetypeDef:
        return self.archetypes[key]  # type: ignore[index]


# --- balance.yaml: strategy.* and relations.* ---------------------------------------------------


class ReviewBalance(_Frozen):
    """The yearly review (67.3)."""

    switch_base: float = Field(ge=0, le=1)  # a year
    two_bad_years: float = Field(ge=0, le=1)  # added after two bad years running
    new_ceo: float = Field(ge=0, le=1)  # added in the year a new leader took over
    bad_growth: float  # yearly revenue growth below this is a bad year
    bad_share: float = Field(ge=0)  # share points lost in the core category: a bad year
    min_years: int = Field(ge=0)  # no switch within this many years of the last
    misfit: float = Field(ge=0, le=1)  # added x (1 - affinity of the current / the best)


class RepositionBalance(_Frozen):
    """Prices steer toward the archetype's price factor (67.2)."""

    band: float = Field(ge=0)  # no need while price / target is within 1 +- band
    span: float = Field(gt=0)  # beyond the band, the gap for need 1
    yearly: float = Field(ge=0, le=1)  # share of the log gap to target closed each January


class PriceWarBalance(_Frozen):
    undercut: float = Field(gt=0, lt=1)  # a competitor priced at least this far below
    gain: float = Field(ge=0)  # ... that gained at least this share over the window
    match: float = Field(gt=0)  # the rival prices at the competitor's price x this
    floor: float = Field(gt=0, le=1)  # but never below its own price x this in one move
    months: int = Field(ge=1)  # a price war lasts this long
    cooldown: int = Field(ge=0)  # months before the same rival starts another


class CopyBalance(_Frozen):
    growth: float = Field(gt=0)  # a product's share gain over the window: a breakout
    min_share: float = Field(ge=0, le=1)  # ... to at least this share of its segment
    delay: Range  # months from the decision to launch (fast follower: 12-24)
    quality: float = Field(ge=0)  # its quality x the breakout's
    feature_share: float = Field(ge=0, le=1)  # of the market's expected features at launch
    cooldown: int = Field(ge=0)  # months before the same rival copies again
    per_breakout: int = Field(ge=1)  # rivals that may copy one breakout
    # M72 (review 12 item 23): category -> the categories a rival selling in it may copy into;
    # empty: any startup category (67.4 before M72)
    related: dict[str, tuple[str, ...]] = Field(default_factory=dict)


class BuyThreatBalance(_Frozen):
    gain: float = Field(ge=0)  # the threat's share gain over the window in the buyer's core
    size: float = Field(gt=0)  # the threat's revenue at most this x the buyer's
    cash_months: float = Field(ge=0)  # the buyer keeps this many months of costs after paying
    cooldown: int = Field(ge=0)


class FoundingBalance(_Frozen):
    """Founding by strategy (67.7)."""

    empty_months: int = Field(ge=1)  # a category without a rival launch this long is empty
    empty_mult: float = Field(ge=0)  # x the founding chance of an empty category
    hot_mult: float = Field(ge=0)  # x the chance of a category with a breakout
    empty_extra: int = Field(ge=0)  # places beyond rivals.startup.max_alive for empty ones
    crowded_mult: float = Field(ge=0)  # x the chance where a startup is already alive


class GuessBalance(_Frozen):
    """The analysts' guess (67.6)."""

    window: int = Field(ge=1)  # months of observed moves read
    min_moves: int = Field(ge=0)  # fewer observed moves: no guess yet
    noise_sd: float = Field(ge=0)  # sd of each archetype's score noise at skill `mid_skill`
    mid_skill: float = Field(gt=0)  # attribute points of average analysts
    skill_power: float = Field(ge=0)  # noise sd x (mid_skill / skill) ^ this
    analysts: int = Field(ge=1)  # the best this many strategy skills of the player's staff
    price_weight: float = Field(ge=0)  # weight of the observed price position
    base: dict[str, float]  # each observed move kind's share for a rival at levers 1 (67.6)
    confidence: Range  # shown as low below lo, high above hi (the score margin)


class StrategyBalance(_Frozen):
    """strategy.* (M62, formulas.md 67)."""

    from_turn: int  # nothing in 67 acts before this month (January 2026: 67.8 target 0)
    review: ReviewBalance
    reposition: RepositionBalance
    price_war: PriceWarBalance
    copy_: CopyBalance = Field(alias="copy")
    buy_threat: BuyThreatBalance
    founding: FoundingBalance
    guess: GuessBalance
    moves_kept: int = Field(ge=1)  # months of reaction records kept
    research_rate: float = Field(ge=0, le=1)  # monthly start chance per research-lever point > 1
    research_margin: float = Field(ge=0)  # lead points a programme stops short of the next era
    hard_rivals_mult: float = Field(ge=1)  # x every reaction's chance with Hard rivals (67.9)


class RelationEventsBalance(_Frozen):
    hostile_bid: float
    poaching: float
    price_war: float
    joint_venture: float
    supply_deal: float
    licence: float


class RelationsBalance(_Frozen):
    """relations.* (M62, formulas.md 67.5)."""

    decay: float = Field(ge=0, le=1)  # share of the score lost each January
    events: RelationEventsBalance
    bands: tuple[
        float, float, float, float
    ]  # hostile < a <= cool < b <= neutral <= c < warm <= d < allied
    grudge: float = Field(ge=0)  # price war chance x (1 + grudge x max(0, -score) / 100)
    ally: float = Field(ge=0, le=1)  # price war chance x (1 - ally x max(0, score) / 100)
    negotiation: float = Field(ge=0, le=1)  # a deal's median moves by this share at +-100
    memory_years: int = Field(ge=1)  # observed events older than this are dropped

    @model_validator(mode="after")
    def _check(self) -> RelationsBalance:
        if list(self.bands) != sorted(self.bands):
            raise ValueError("relations.bands must be ascending")
        return self
