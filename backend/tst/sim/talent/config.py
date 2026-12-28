"""Schemas for M70's tunables and data (docs/formulas.md 69): balance.yaml's `talent.*` keys and
universities.yaml. Model definitions only (no file reads)."""

from __future__ import annotations

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from tst.sim.scale import ATTR_MAX, EXACT_HALF_WIDTH

# Skill families: skills.yaml's groups, as M63's mentoring reads them (68.4).
FAMILIES: Final = ("technical", "business", "leadership")
# 69.2: where a find comes from. Append only.
type Source = Literal["rival", "freelancer", "graduate", "student"]
SOURCES: Final[tuple[Source, ...]] = ("rival", "freelancer", "graduate", "student")
# 69.5: partnership kinds. Append only.
type PartnershipKind = Literal["research", "careers"]
PARTNERSHIP_KINDS: Final[tuple[PartnershipKind, ...]] = ("research", "careers")
# 69.7: course levels, in order. Append only.
COURSE_LEVELS: Final = ("foundation", "advanced", "expert")
GRADES: Final = (1, 2, 3, 4, 5)  # tunable-exempt: the prestige and strength scale (69.5)
TOP_GRADE: Final = GRADES[-1]


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class TalentEnergy(_Frozen):
    assign: int = Field(ge=0)  # founder energy to assign a scout
    partnership: int = Field(ge=0)  # to sign a partnership
    approach: int = Field(ge=0)  # to approach a prospect


class ScoutBalance(_Frozen):
    capacity: int = Field(ge=1)  # people a scout watches at once
    travel_cents: dict[str, int]  # region -> cents a month an assigned scout costs


class FindBalance(_Frozen):
    base: float = Field(ge=0)  # people a month at network 10
    per_network: float = Field(ge=0)  # + this x (network - 10) / 10
    reputation: float = Field(ge=0)  # x (1 + this x (R - 50) / 50)
    rival_share: float = Field(ge=0, le=1)  # chance a find is a rival's employee
    levels: dict[str, float] = Field(min_length=1)  # level -> weight of a generated find
    looks: int = Field(ge=1)  # people a scout weighs for each generated find (the best read)


class PoolBalance(_Frozen):
    cap: int = Field(ge=1)  # entries a company's pool holds
    listed_months: int = Field(ge=1)  # months an entry not on the shortlist stays


class WatchBalance(_Frozen):
    strength: float = Field(gt=0, lt=1)  # share of a half-width one watched month removes
    specialism: float = Field(gt=0)  # x for skills of the scout's specialism
    other: float = Field(gt=0)  # x for other skills
    potential: float = Field(gt=0)  # x for potential

    @model_validator(mode="after")
    def _check(self) -> WatchBalance:
        if self.strength * max(self.specialism, self.other, self.potential) >= 1:
            raise ValueError("watch.strength x a multiplier must stay below 1")
        return self


class BiasBalance(_Frozen):
    free_from: float = Field(gt=1, le=ATTR_MAX)  # judgement from which a scout has no bias
    pa_sd: float = Field(ge=0)  # potential points
    skill_sd: float = Field(ge=0)  # skill points


class ReportBalance(_Frozen):
    star: float  # potential midpoint for "a future star"
    approach: float  # for "worth an approach"
    solid: float  # for "a solid hire"
    early: float = Field(ge=0, le=1)  # below this confidence, "an early look"
    content_loyalty: float = Field(ge=1, le=ATTR_MAX)  # displayed loyalty: "happy where they are"
    # M75: the smallest half-widths a report is read with; at least §4's exact threshold, so no
    # setting can make a report exact
    min_hw_pa: float = Field(ge=EXACT_HALF_WIDTH)  # potential points
    min_hw_skill: float = Field(ge=EXACT_HALF_WIDTH)  # skill points

    @model_validator(mode="after")
    def _check(self) -> ReportBalance:
        if not self.star > self.approach > self.solid:
            raise ValueError("report thresholds must fall: star > approach > solid")
        return self


class ReputationWord(_Frozen):
    at: float = Field(ge=0, le=100)
    word: str = Field(min_length=1)


class PartnershipBalance(_Frozen):
    research_cents: int = Field(gt=0)  # a research grant a year at prestige 3
    careers_cents: int = Field(gt=0)  # a careers partnership a year at prestige 3
    prestige_fee: dict[int, float]  # prestige -> x on the fee
    goodwill_per_year: float = Field(ge=0)  # a research grant's goodwill a year
    goodwill_decay: float = Field(ge=0, lt=1)  # share of goodwill lost a year
    goodwill_words: tuple[ReputationWord, ...] = Field(min_length=1)  # shown bands

    @model_validator(mode="after")
    def _check(self) -> PartnershipBalance:
        if tuple(sorted(self.prestige_fee)) != GRADES:
            raise ValueError("prestige_fee needs prestige 1 to 5")
        return self


class UniversityBalance(_Frozen):
    pa_base: float  # graduates' mean potential at prestige 3
    pa_per_prestige: float  # + this a prestige step
    pa_sd: float = Field(ge=0)
    min_gap: float = Field(ge=0)  # potential at least CA + this
    strength_skill: float = Field(ge=0)  # family skills + this x (strength - 3)
    final_share: float = Field(ge=0, le=1)  # share of a class graduating this year
    class_month: int = Field(ge=1, le=12)  # month a class is seen (April)
    size_mult: float = Field(gt=0)  # x every university's class_size
    intro_judgement: float = Field(ge=1, le=ATTR_MAX)  # a careers office's first look (§4)


class InternBalance(_Frozen):
    cap_base: int = Field(ge=0)
    per_partnership: int = Field(ge=0)  # + this a careers partnership
    per_headcount: int = Field(ge=1)  # + one per this many staff
    pay_cents: int = Field(ge=0)  # a month
    months: int = Field(ge=1)
    start_month: int = Field(ge=1, le=12)  # June


class AcceptBalance(_Frozen):
    base: float
    reputation: float  # x (R - 50) / 50
    goodwill: float  # x goodwill / 100
    prestige: float  # - x (prestige - 3)
    morale: float  # an intern's x (morale - 65) / 35
    mentor: float  # an intern with a mentor
    project: float  # an intern whose unit launched over the summer
    floor: float = Field(ge=0, le=1)
    ceiling: float = Field(ge=0, le=1)


class ReputationBalance(_Frozen):
    start: float = Field(ge=0, le=100)
    revert: float = Field(ge=0, lt=1)  # share of the gap to 50 closed a month
    promotion: float = Field(ge=0)
    graduate_growth: float = Field(ge=0)  # a month, an own graduate whose CA rose this year
    layoff: float = Field(ge=0)
    resignation: float = Field(ge=0)
    broken_promise: float = Field(ge=0)
    words: tuple[ReputationWord, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _check(self) -> ReputationBalance:
        ats = [w.at for w in self.words]
        if ats != sorted(ats) or ats[0] != 0:
            raise ValueError("reputation.words start at 0 and rise")
        return self


class RivalsTalentBalance(_Frozen):
    shortlist: float = Field(ge=0, le=1)  # x appetite: chance a month a rival shortlists one
    picks: int = Field(ge=1)  # pool people a rival compares
    sign: float = Field(ge=0, le=1)  # chance a month a shortlisted prospect signs
    sign_contested: float = Field(ge=0, le=1)  # ...once the player has approached them
    graduate_poach: float = Field(ge=0, le=1)  # x appetite: an approach to a graduate a month
    graduate_offer: float = Field(ge=1)  # x salary


class CourseDef(_Frozen):
    cost_cents: int = Field(gt=0)
    months: int = Field(ge=1)
    gain: float = Field(gt=0)  # skill points over the course, at full room


class TrainingBalance(_Frozen):
    courses: dict[str, CourseDef]
    room_span: float = Field(gt=0)  # PA - CA that gives full room
    time_share: float = Field(ge=0, lt=1)  # output a person on a course gives up
    learning_morale: float = Field(ge=0)
    other_morale: float = Field(ge=0)
    centre_kind: str  # facility.kinds key of the training centre
    centre_cost_cut: float = Field(ge=0, lt=1)
    centre_gain: float = Field(ge=0)

    @model_validator(mode="after")
    def _check(self) -> TrainingBalance:
        if set(self.courses) != set(COURSE_LEVELS):
            raise ValueError(f"training.courses must be {list(COURSE_LEVELS)}")
        return self


class TalentBalance(_Frozen):
    """balance.yaml `talent` (formulas.md 69)."""

    energy: TalentEnergy
    scout: ScoutBalance
    find: FindBalance
    pool: PoolBalance
    watch: WatchBalance
    bias: BiasBalance
    report: ReportBalance
    partnership: PartnershipBalance
    university: UniversityBalance
    intern: InternBalance
    accept: AcceptBalance
    intake_month: int = Field(ge=1, le=12)  # September
    reputation: ReputationBalance
    rivals: RivalsTalentBalance
    training: TrainingBalance


# --- universities.yaml (69.5) --------------------------------------------------------------


class University(_Frozen):
    id: int = Field(ge=1)  # stable, append-only
    key: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    name: str = Field(min_length=1)
    region: str
    country: str = Field(min_length=1)
    founded: int
    prestige: int = Field(ge=1, le=TOP_GRADE)
    strengths: dict[str, int]
    class_size: int = Field(ge=1)

    @model_validator(mode="after")
    def _check(self) -> University:
        if sorted(self.strengths) != sorted(FAMILIES):
            raise ValueError(f"{self.key}: strengths need exactly {list(FAMILIES)}")
        if any(v not in GRADES for v in self.strengths.values()):
            raise ValueError(f"{self.key}: strengths are 1-5")
        return self


class UniversitiesFile(_Frozen):
    universities: tuple[University, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _check(self) -> UniversitiesFile:
        ids = [u.id for u in self.universities]
        keys = [u.key for u in self.universities]
        if len(set(ids)) != len(ids) or len(set(keys)) != len(keys):
            raise ValueError("university ids and keys must be unique")
        if ids != sorted(ids):
            raise ValueError("universities are listed by id (append only)")
        return self

    def get(self, key: str) -> University | None:
        for u in self.universities:
            if u.key == key:
                return u
        return None

    def require(self, key: str) -> University:
        u = self.get(key)
        if u is None:
            raise KeyError(key)
        return u
