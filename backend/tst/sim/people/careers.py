"""People depth's records (docs/formulas.md 68, M63): GameState's `careers` sub-state.

- `CareerRecord`: one person's ambitions (HIDDEN), what they have said they want (public), and
  the engine's career facts the ambitions read (level since, the CA mark, the last launch, the
  contract's term, a raise request).
- `ReasonLog`: one person's morale reasons (68.8), newest last.
- `MentorPair`: a mentee and their mentor (68.4).
- `ApproachNote`: whether the person told the player of a rival's approach (68.7).

`CareerRecord.ambitions` and the records' engine facts never reach the API or a prompt: the
API reads a record only through `tst.api.careers_views`, which lists exactly what it shows."""

from __future__ import annotations

from dataclasses import dataclass, field

from tst.sim.hidden import HIDDEN


@dataclass(frozen=True, slots=True)
class CareerRecord:
    person_id: int
    company_id: int
    # HIDDEN: one or two of careers_config.AMBITIONS
    ambitions: tuple[str, ...] = field(metadata=HIDDEN)
    drawn_turn: int  # the month they were stored
    level: str  # their level last month (a promotion is a level above it)
    level_since: int  # the month they reached it
    ca_mark: float = field(metadata=HIDDEN)  # HIDDEN: true CA at the year's mark (68.3)
    mark_turn: int
    joined_turn: int
    last_launch_turn: int | None = None  # a product their unit works on went live
    contract_until: int | None = None  # the contract's term ends (68.6); None: from joining
    stated: tuple[str, ...] = ()  # PUBLIC: the wishes they stated (68.2), right or wrong
    stated_turn: int | None = None
    raise_asked_turn: int | None = None  # an open raise request (68.3)
    last_request_turn: int | None = None  # the last request made


@dataclass(frozen=True, slots=True)
class ReasonEntry:
    turn: int
    key: str  # a reason key (tst.sim.people.reasons.REASON_WORDS)
    points: float  # morale points, signed


@dataclass(frozen=True, slots=True)
class ReasonLog:
    person_id: int
    entries: tuple[ReasonEntry, ...] = ()


@dataclass(frozen=True, slots=True)
class MentorPair:
    mentee_id: int
    mentor_id: int
    company_id: int
    start_turn: int


@dataclass(frozen=True, slots=True)
class ApproachNote:
    """Kept for good (an answered approach leaves state, its rival move stays in history)."""

    approach_id: int
    told: bool
    rival_id: int = 0
    made_turn: int = 0


@dataclass(frozen=True, slots=True)
class ContractClauses:
    """The clauses of a person's current contract (71.4, M77), as agreed: both sides know them.
    A new contract replaces them; they end when the person leaves."""

    person_id: int
    company_id: int
    signed_turn: int
    until_turn: int  # the contract's term end, when a loyalty bonus falls due
    release_cents: int = 0  # a rival that pays this may take them; 0 none
    bonus_cents: int = 0  # paid at until_turn if they are still here
    bonus_paid: bool = False
    noncompete_months: int = 0
    notice_months: int = 1
    cliff_months: int = 0  # the options' own cliff and schedule; 0 for 14.2's
    vesting_months: int = 0


@dataclass(frozen=True, slots=True)
class CareersState:
    """Every collection sorted by its id (person, mentee, approach)."""

    records: tuple[CareerRecord, ...] = ()
    reasons: tuple[ReasonLog, ...] = ()
    mentors: tuple[MentorPair, ...] = ()
    notes: tuple[ApproachNote, ...] = ()
    clauses: tuple[ContractClauses, ...] = ()  # M77 (71.4)
    _index: dict[str, dict[int, object]] = field(
        default_factory=dict, init=False, repr=False, compare=False, hash=False
    )

    def _by(self, name: str, attr: str) -> dict[int, object]:
        hit = self._index.get(name)
        if hit is None:
            hit = {getattr(x, attr): x for x in getattr(self, name)}
            self._index[name] = hit
        return hit

    def record(self, person_id: int) -> CareerRecord | None:
        x = self._by("records", "person_id").get(person_id)
        return x if isinstance(x, CareerRecord) else None

    def reason_log(self, person_id: int) -> ReasonLog | None:
        x = self._by("reasons", "person_id").get(person_id)
        return x if isinstance(x, ReasonLog) else None

    def mentor_of(self, mentee_id: int) -> MentorPair | None:
        x = self._by("mentors", "mentee_id").get(mentee_id)
        return x if isinstance(x, MentorPair) else None

    def mentees_of(self, mentor_id: int) -> tuple[MentorPair, ...]:
        return tuple(p for p in self.mentors if p.mentor_id == mentor_id)

    def note(self, approach_id: int) -> ApproachNote | None:
        x = self._by("notes", "approach_id").get(approach_id)
        return x if isinstance(x, ApproachNote) else None

    def clause_of(self, person_id: int) -> ContractClauses | None:
        x = self._by("clauses", "person_id").get(person_id)
        return x if isinstance(x, ContractClauses) else None
