"""The tutorial campaign's data (M65; `tutorial.yaml`): model definitions only, so
`tst.sim.data_models` can import them without a cycle (as `modes.config`).

A chapter is a historical scenario's start (30.3, M51) with a checklist goal: a few steps,
each a pure check of state, and a coach's line for each. The chapter is played as a scenario
game whose `GameMode.scenario` is "tutorial/<key>" (never a scenarios.yaml key), so its save
has the same shape as any scenario's."""

from __future__ import annotations

from typing import Final, Literal

from pydantic import Field, model_validator

from tst.sim.modes.config import HistoricalScenario, _Frozen

TUTORIAL_PREFIX: Final = "tutorial/"

type StepCheck = Literal[
    "hires",  # `n` people on the staff besides the founder
    "launched",  # a product launched
    "customers",  # `n` customers across the company's live products
    "marketing",  # a marketing budget on a live product
    "price_changed",  # a segment of the chapter's first product priced away from its start
    "round",  # a `series` round closed since the start
    "arr_gate",  # ARR at least the gate of round `series` (finance.round.gate_arr_cents)
    "responded",  # the first product answered a rival: a lower price, marketing or a new segment
    "customers_growth",  # customers at least `ratio` x the first product's at the start
    "regions",  # a product live in `n` regions
    "seat",  # the executive seat `seat` filled
    "board",  # the board's average confidence at least ipo.board_min_confidence
    "listed",  # the company is listed
    "acquired",  # an acquisition closed since the start
    "integrated",  # an acquisition closed since the start and integrated (28.5)
]
# The fields each check needs
CHECK_FIELDS: Final[dict[str, tuple[str, ...]]] = {
    "hires": ("n",),
    "customers": ("n",),
    "round": ("series",),
    "arr_gate": ("series",),
    "customers_growth": ("ratio",),
    "regions": ("n",),
    "seat": ("seat",),
}


class TutorialStep(_Frozen):
    key: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    text: str = Field(min_length=1)  # the step in words, as the checklist shows it
    hint: str = Field(min_length=1)  # the coach's line while this is the next step
    screen: str  # an unlocks.SYSTEMS key the step links to
    # M71: the route where the step is done, when it is not the system's own screen (a
    # seed round is on Capital, Fundraising, not Finance's Statements); the coach shows there
    path: str | None = Field(default=None, pattern=r"^[a-z][a-z0-9_/-]*$")
    check: StepCheck
    n: int | None = Field(default=None, ge=1)
    series: str | None = None
    seat: str | None = None
    ratio: float | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def _fields(self) -> TutorialStep:
        missing = [f for f in CHECK_FIELDS.get(self.check, ()) if getattr(self, f) is None]
        if missing:
            raise ValueError(f"step {self.key!r}: {self.check} needs {', '.join(missing)}")
        return self


class Undercut(_Frozen):
    """Chapter 3's scripted rival: at the start, the rival product with the most customers in
    the first product's category is priced at `share` of the player's start price in each
    segment they share (an existing rival's own price lever, set once)."""

    share: float = Field(gt=0, lt=1)
    quality: float | None = Field(default=None, ge=0, le=100)  # its quality, if given
    # M67r-B (review 11 item 19): the rival company undercut, by name, so the coach names the
    # same one at any month; None (or not selling) = the fallback rule (tutorial.undercut_of)
    company: str | None = None


class TutorialAchievement(_Frozen):
    """A tutorial achievement (a set of its own, outside M25's)."""

    key: str = Field(pattern=r"^tutorial_[a-z0-9_]+$")
    label: str = Field(min_length=1)
    description: str = Field(min_length=1)


class TutorialChapter(HistoricalScenario):
    """One chapter: a start (the historical fields), its steps and the coach's intro. Its goal
    has kind "tutorial" (every step at once, judged each month; 63.1's judge)."""

    intro: str = Field(min_length=1)  # the coach's opening, shown on the chapter's first screen
    steps: tuple[TutorialStep, ...] = Field(min_length=1)
    undercut: Undercut | None = None
    achievement: TutorialAchievement

    @model_validator(mode="after")
    def _shape(self) -> TutorialChapter:
        if self.goal.kind != "tutorial":
            raise ValueError(f"chapter {self.key!r}: the goal's kind is 'tutorial'")
        keys = [s.key for s in self.steps]
        if len(set(keys)) != len(keys):
            raise ValueError(f"chapter {self.key!r}: step keys must differ")
        first = {"price_changed", "responded", "customers_growth"}
        if not self.products and any(s.check in first for s in self.steps):
            raise ValueError(f"chapter {self.key!r}: its steps read a first product it lacks")
        return self


class TutorialFile(_Frozen):
    chapters: tuple[TutorialChapter, ...] = Field(min_length=1)
    graduate: TutorialAchievement  # every chapter completed

    @model_validator(mode="after")
    def _unique(self) -> TutorialFile:
        keys = [c.key for c in self.chapters]
        if len(set(keys)) != len(keys):
            raise ValueError("chapter keys must differ")
        names = [c.achievement.key for c in self.chapters] + [self.graduate.key]
        if len(set(names)) != len(names):
            raise ValueError("tutorial achievement keys must differ")
        return self
