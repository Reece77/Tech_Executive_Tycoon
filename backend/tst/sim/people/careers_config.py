"""Schemas for M63's tunables (docs/formulas.md 68): the `careers.*`, `promises.*`,
`mentoring.*` and `chemistry.*` keys of balance.yaml. Model definitions only (no file reads)."""

from __future__ import annotations

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from tst.sim.facilities.config import Range
from tst.sim.scale import ATTR_MAX, ATTR_MIN

# 68.1: the ambition kinds, in draw order. Append only: a kind's index orders the draws.
type Ambition = Literal[
    "title", "money", "impact", "autonomy", "learning", "stability", "family_time"
]
AMBITIONS: Final[tuple[Ambition, ...]] = (
    "title",
    "money",
    "impact",
    "autonomy",
    "learning",
    "stability",
    "family_time",
)
STAGES: Final = ("early", "mid", "late")  # 68.1's career stages
TRAITS: Final = (
    "ambition",
    "loyalty",
    "professionalism",
    "temperament",
    "adaptability",
    "risk_appetite",
    "ego",
    "integrity",
    "sociability",
)
# 68.5: the promises a one-to-one can make, by the stated wish they answer. Append only.
PERSON_PROMISES: Final = ("promotion", "raise", "project", "team", "time_off", "mentor")
PROMISE_FOR: Final[dict[str, str]] = {
    "title": "promotion",
    "money": "raise",
    "impact": "project",
    "autonomy": "team",
    "family_time": "time_off",
    "learning": "mentor",
    "stability": "promotion",
}
# 68.6: a contract talk's occasions. Append only.
OCCASIONS: Final = ("hire", "renewal", "raise", "counter", "poach")
TEMPERS: Final = ("hot", "measured", "cold")


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class AmbitionsBalance(_Frozen):
    second_chance: float = Field(ge=0, le=1)  # chance of a second ambition (68.1)
    base: dict[str, float]  # kind -> base weight
    stage: dict[str, dict[str, float]]  # stage -> kind -> x on the weight
    trait: dict[str, dict[str, float]]  # kind -> trait -> slope on (trait - 10.5) / 9.5
    floor: float = Field(gt=0)  # a weight never falls below this
    early_below: int = Field(ge=1)  # age under this is early career
    late_from: int = Field(ge=1)  # age from this is late career

    @model_validator(mode="after")
    def _check(self) -> AmbitionsBalance:
        if set(self.base) != set(AMBITIONS):
            raise ValueError(f"careers.ambitions.base needs exactly {list(AMBITIONS)}")
        if set(self.stage) != set(STAGES):
            raise ValueError(f"careers.ambitions.stage needs exactly {list(STAGES)}")
        for table in self.stage.values():
            if not set(table) <= set(AMBITIONS):
                raise ValueError("careers.ambitions.stage names an unknown ambition")
        for kind, table in self.trait.items():
            if kind not in AMBITIONS or not set(table) <= set(TRAITS):
                raise ValueError(f"careers.ambitions.trait: bad {kind!r}")
        if self.early_below >= self.late_from:
            raise ValueError("careers.ambitions: early_below must be under late_from")
        return self


class RevealBalance(_Frozen):
    base: float = Field(ge=0, le=1)  # chance the stated wish is the first ambition at trust 0
    per_trust: float = Field(ge=0)  # ...plus this a trust point
    clear_trust: float  # from this trust both ambitions are stated, truly


class ProgressBalance(_Frozen):
    title_months: int = Field(ge=1)  # months at a level that make title's satisfaction 0
    money_span: float = Field(gt=0)  # pay over the market mid that makes money's 1
    raise_bonus: float = Field(ge=0)  # money's bonus for 12 months after a raise
    raise_months: int = Field(ge=1)  # ...for this many months
    impact_months: int = Field(ge=1)  # months since a launch that make impact's 0
    autonomy_default: float = Field(ge=-1, le=1)  # autonomy without a unit or remote work
    learning_span: float = Field(gt=0)  # CA points a year that make learning's 1
    learning_min_months: int = Field(ge=1)  # learning reads no CA change under this
    stable: float = Field(ge=-1, le=1)  # stability with a runway term of 0 or more
    family_default: float = Field(ge=-1, le=1)  # family time in the office
    family_crowded: float = Field(ge=0)  # ...less this in a crowded office


class CareerMorale(_Frozen):
    points: float = Field(ge=0)  # morale points an ambition's full satisfaction adds
    second_weight: float = Field(ge=0, le=1)  # the second ambition's weight
    cap: float = Field(ge=0)  # W_amb's bound either way


class RaiseRequest(_Frozen):
    below: float = Field(gt=0)  # asks when paid under this x the market mid
    every_months: int = Field(ge=1)  # at most one request in this many months
    chance: float = Field(ge=0, le=1)  # chance a month of asking
    wait_months: int = Field(ge=1)  # unanswered this long, it lapses
    ignored: float = Field(ge=0)  # morale points a lapsed request costs


class ContractBalance(_Frozen):
    default_term: int = Field(ge=1)  # months a contract runs from its start
    terms: tuple[int, ...]  # the terms a package may choose, months
    equity_bp: tuple[int, ...]  # the options a package may offer, bp of fully diluted
    money_premium: float = Field(ge=0)  # +R with money among the ambitions
    morale_weight: float = Field(ge=0)  # x (55 - morale) / 100
    morale_mid: float = Field(ge=0, le=100)
    loyalty_weight: float = Field(ge=0)  # x (loyalty - 10.5) / 9.5, subtracted
    occasion: dict[str, float]  # occasion -> +R
    counter_share: float = Field(gt=0)  # a counter's R is at least this x the rival's offer
    equity_value: float = Field(ge=0)  # -R a 1% of options
    title_value: tuple[float, float]  # -R for a title (without, with title among ambitions)
    term_value: float = Field(ge=0)  # -R a year beyond the first, with stability
    r_clamp: Range  # R / V bounds
    spread: float = Field(gt=0)  # the aspiration is R x (1 + spread)
    walk_morale: float = Field(ge=0)  # morale a renewal's or raise's walk-away costs
    # M67r-B (ruling 6): an expired contract rolls on at current pay, costing morale and
    # raising the leaving chance each month until it is renewed
    overdue_morale: float = Field(ge=0)  # morale target points a month overdue
    overdue_morale_max: float = Field(ge=0)  # ...at most
    overdue_leave: float = Field(ge=0)  # resignation chance x (1 + this x months overdue)

    @model_validator(mode="after")
    def _check(self) -> ContractBalance:
        if set(self.occasion) != set(OCCASIONS):
            raise ValueError(f"careers.contract.occasion needs exactly {list(OCCASIONS)}")
        if not self.terms or not self.equity_bp:
            raise ValueError("careers.contract needs terms and equity choices")
        return self


class ClausesBalance(_Frozen):
    """M77 (71.4): the clauses a contract talk with an employee can carry."""

    release_pct: tuple[int, ...]  # the release fee choices, % of a year's salary (0 none)
    bonus_pct: tuple[int, ...]  # the loyalty bonus choices, % of a year's salary (0 none)
    noncompete_months: tuple[int, ...]  # the choices, months (0 none)
    notice_months: tuple[int, ...]  # the choices, months (the first is the default)
    vesting: tuple[tuple[int, int], ...]  # (cliff, schedule) months; the first is 14.2's
    release_ask: float = Field(ge=0)  # +R / V a full year's salary of release fee
    release_ask_max: float = Field(ge=0)  # ...at most
    bonus_worth: float = Field(ge=0)  # -R / V x the bonus as a share of salary, over the years
    noncompete_ask: float = Field(ge=0)  # +R / V a year of enforceable non-compete
    notice_ask: float = Field(ge=0)  # +R / V a month of notice beyond the default
    vest_ask: float = Field(ge=0)  # +R / V a year of schedule beyond 14.2's, with options
    taste: float = Field(ge=0, lt=1)  # an ask x (1 - this x (loyalty - 10.5) / 9.5)
    meet_scale: float = Field(gt=0)  # a rival meets the fee with chance this / (fee / salary)
    meet_max: float = Field(ge=0, le=1)  # ...at most
    meet_cash: float = Field(gt=0)  # ...and only with cash of this x the fee
    noncompete_pull: float = Field(ge=0)  # -poach score a year of enforceable non-compete
    bonus_hold: float = Field(ge=0)  # -poach score x the bonus still to come / salary
    cliff_hold: float = Field(ge=0)  # -poach score before the options' cliff
    bonus_leave: float = Field(ge=0, le=1)  # resignation chance x this while a bonus is due
    cliff_leave: float = Field(ge=0, le=1)  # ...and x this before the options' cliff

    @model_validator(mode="after")
    def _check(self) -> ClausesBalance:
        for name in ("release_pct", "bonus_pct", "noncompete_months"):
            if not getattr(self, name) or getattr(self, name)[0] != 0:
                raise ValueError(f"careers.clauses.{name} starts with 0 (none)")
        if not self.notice_months or not self.vesting:
            raise ValueError("careers.clauses needs notice and vesting choices")
        if any(cliff > months for cliff, months in self.vesting):
            raise ValueError("careers.clauses.vesting: a cliff is within its schedule")
        return self


class NoncompeteRule(_Frozen):
    """The longest restraint a place allows (noncompete.yaml, 71.4)."""

    place: str  # a cities.yaml key, or a countries.yaml key
    max_months: int = Field(ge=0)  # 0: void
    changes: tuple[tuple[str, int], ...] = ()  # (YYYY-MM it takes effect, months)
    pay_share: float = Field(default=0.0, ge=0, le=1)  # of salary, paid during the restraint
    source: str = Field(min_length=1)


class NoncompeteFile(_Frozen):
    noncompete: tuple[NoncompeteRule, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _check(self) -> NoncompeteFile:
        places = [r.place for r in self.noncompete]
        if len(set(places)) != len(places):
            raise ValueError("noncompete.yaml: a place is listed twice")
        for r in self.noncompete:
            months = [m for m, _ in r.changes]
            if months != sorted(months) or any(len(m) != len("2010-01") for m in months):
                raise ValueError(f"noncompete.yaml {r.place}: changes are YYYY-MM, in order")
        return self


class PoachBalance(_Frozen):
    money_weight: float = Field(ge=0)  # x (offer / salary - 1) with money among ambitions
    title_pull: float = Field(ge=0)  # with title and title_months at the level
    stability_hold: float = Field(ge=0)  # with stability
    unmet_pull: float = Field(ge=0)  # x max(0, -s) for each other ambition
    tell_base: float = Field(ge=0, le=1)  # chance an approach is told
    tell_loyalty: float = Field(ge=0)  # ...plus this x (loyalty - 10.5) / 9.5
    tell_trust: float = Field(ge=0)  # ...plus this x trust / 100


class ReasonsBalance(_Frozen):
    min_points: float = Field(ge=0)  # an entry is kept from this size
    keep_months: int = Field(ge=12)  # entries are kept this many months
    top: int = Field(ge=1)  # reasons shown


class CareersBalance(_Frozen):
    ambitions: AmbitionsBalance
    reveal: RevealBalance
    progress: ProgressBalance
    morale: CareerMorale
    passed_over: float = Field(ge=0)  # morale a passed-over unit-mate with title loses
    raise_request: RaiseRequest
    contract: ContractBalance
    clauses: ClausesBalance  # M77 (71.4)
    poach: PoachBalance
    reasons: ReasonsBalance
    reactions: dict[str, str]  # temper -> a key person's reaction to a broken promise
    hot_below: float  # temperament under this reacts hot
    cold_above: float  # temperament over this reacts cold

    @model_validator(mode="after")
    def _check(self) -> CareersBalance:
        if set(self.reactions) != set(TEMPERS):
            raise ValueError(f"careers.reactions needs exactly {list(TEMPERS)}")
        return self


class PromisesBalance(_Frozen):
    months: dict[str, int]  # kind -> deadline, months out
    raise_share: float = Field(gt=0, lt=1)  # a raise promise: salary x (1 + this)
    team_size: int = Field(ge=1)  # a team promise: leading a unit of at least this many
    kept_morale: float = Field(ge=0)
    kept_loyalty: float = Field(ge=0)
    kept_trust: float = Field(ge=0)
    broken_mult: float = Field(ge=1)
    memory_years: int = Field(ge=1)
    memory_morale: float = Field(ge=0)
    leave_mult: float = Field(ge=1)
    memory_pull: float = Field(ge=0)
    key_ca: float = Field(ge=0)  # a key person from this current ability

    @model_validator(mode="after")
    def _check(self) -> PromisesBalance:
        if set(self.months) != set(PERSON_PROMISES):
            raise ValueError(f"promises.months needs exactly {list(PERSON_PROMISES)}")
        return self


class MentoringBalance(_Frozen):
    max_mentees: int = Field(ge=1)
    gain: float = Field(ge=0)
    clash: float = Field(ge=0, le=1)
    q_mid: float
    q_span: float = Field(gt=0)
    r_span: float = Field(gt=0)
    time_cost: float = Field(ge=0, lt=1)  # share of the mentor's output a mentee costs
    mentor_levels: tuple[str, ...]  # levels a mentor may be at
    mentee_levels: tuple[str, ...]  # levels a mentee may be at

    @model_validator(mode="after")
    def _in_range(self) -> MentoringBalance:
        """M71r-A (review 12 R12-29): the skill that teaches nothing and the one that teaches
        fully both on the attribute scale, so every mentoring skill reads differently."""
        if not ATTR_MIN <= self.q_mid < self.q_mid + self.q_span <= ATTR_MAX:
            raise ValueError("mentoring.q_mid and q_mid + q_span must lie in [1, 20]")
        return self


class ChemistryBalance(_Frozen):
    span: float = Field(gt=0)  # relationship that counts as full chemistry
    settle_months: int = Field(ge=1)  # months together for a pair's full weight
    max_effect: float = Field(ge=0, lt=1)  # output moves within +/- this
    # 68.10: the player's estimate, from the labels they see (never the true values)
    label_points: dict[str, float]  # relationship label -> the value it stands for
    bands: tuple[float, float, float, float]  # shown c: poor / weak / neutral / good / strong
    mentor_bands: dict[str, str]  # relationship label -> a mentor pair's shown effect

    @model_validator(mode="after")
    def _check(self) -> ChemistryBalance:
        from tst.sim.people.relationships import LABELS

        if set(self.label_points) != set(LABELS) or set(self.mentor_bands) != set(LABELS):
            raise ValueError(f"chemistry.label_points and mentor_bands need exactly {LABELS}")
        if list(self.bands) != sorted(self.bands):
            raise ValueError("chemistry.bands rise")
        return self
