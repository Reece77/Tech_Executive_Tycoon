"""Schemas for M77's board tunables (docs/formulas.md 71.1-71.3): the `board_room.*` keys of
balance.yaml. Model definitions only (no file reads)."""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, model_validator

from tst.sim.facilities.config import Range

MILESTONES: Final = ("launch", "region", "ipo_ready")  # append only: the draw's order
REQUEST_KINDS: Final = ("cut_burn", "hire_cfo", "independent", "delay_region")  # append only
ASK_KINDS: Final = ("budget", "deal", "ipo")
LINES: Final = ("ipo", "deal", "raise")  # decisions the board votes on (71.2)
# M48's board moves (59.1) a request can be negotiated with
REQUEST_MOVES: Final = ("explain", "commit", "push_back")


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ExpectationsBalance(_Frozen):
    growth_fade: float = Field(gt=0, le=1)  # the target is recent growth x this...
    growth_floor: float = Field(gt=0)  # ...at least this, at most the last round's expectation
    growth_noise: float = Field(ge=0, lt=1)  # x (1 +/- this), drawn
    margin_fade: float = Field(gt=0, le=1)  # last year's operating margin x this
    margin_cap: float = Field(gt=0, lt=1)  # no board asks for more
    runway_months: Range  # the runway asked for, within these months
    ipo_ready_share: float = Field(gt=0, le=1)  # ARR over this share of 25.1's floor
    weights: dict[str, float]  # milestone -> weight among the eligible
    behind: float = Field(gt=0, le=1)  # progress under this share of the target is off track
    points: dict[str, float]  # growth, money, milestone: confidence target points, met or missed
    late_month: int = Field(ge=1, le=12)  # an unreached milestone counts against from this month
    verdict_points: float = Field(ge=0)  # once in December: all met +, none met -

    @model_validator(mode="after")
    def _check(self) -> ExpectationsBalance:
        if set(self.weights) != set(MILESTONES):
            raise ValueError(f"board_room.expect.weights needs exactly {list(MILESTONES)}")
        if set(self.points) != {"growth", "money", "milestone"}:
            raise ValueError("board_room.expect.points needs growth, money and milestone")
        return self


class DecisionsBalance(_Frozen):
    deal_line: float = Field(ge=0, le=100)  # confidence for a large acquisition
    deal_share: float = Field(gt=0)  # large: the price over this share of the company's value
    raise_line: float = Field(ge=0, le=100)  # confidence for a secondary offering
    leniency: float = Field(ge=0)  # the most a board's true line sits under the published one
    warn_margin: float = Field(ge=0)  # it warns within this many points above a line
    clear_margin: float = Field(ge=0)  # ...and again only after rising this far above it


class RequestsBalance(_Frozen):
    chance: float = Field(ge=0, le=1)  # a month, at `calm` confidence or above
    uneasy_chance: float = Field(ge=0, le=1)  # a month, below it
    calm: float = Field(ge=0, le=100)
    spacing: int = Field(ge=1)  # months from one request to the next at the earliest
    lapse: int = Field(ge=1)  # months an unanswered request waits
    cut: Range  # share of the net burn to cut
    cut_months: int = Field(ge=1)
    cut_runway: int = Field(ge=1)  # asked only with fewer months of runway than this
    cfo_months: int = Field(ge=1)
    independents: int = Field(ge=1)  # asked for while the board has fewer
    independent_months: int = Field(ge=1)
    delay_months: int = Field(ge=1)
    accepted: float = Field(ge=0)  # points to every voting director when accepted
    kept: float = Field(ge=0)
    missed: float = Field(ge=0)
    refused: float = Field(ge=0)
    dropped: float = Field(ge=0)  # pushed back and won
    lapsed: float = Field(ge=0)
    failed_talk: float = Field(ge=0)  # a negotiation that moved nobody
    memory_months: int = Field(ge=0)  # a refusal or a broken yes is remembered this long
    memory_points: float = Field(ge=0)  # off an ask's score for each one remembered
    moves: dict[str, float]  # move -> base score of a negotiation
    skill_weight: float = Field(ge=0)  # x (the founder's meeting factor - 1)
    trust_weight: float = Field(ge=0)  # x (confidence - 50) / 100
    firmness: Range  # drawn; the score a negotiation must reach
    ease: float = Field(gt=0, lt=1)  # a softened cut is this share of the first
    extra_months: int = Field(ge=0)  # an explained delay adds this many months

    @model_validator(mode="after")
    def _check(self) -> RequestsBalance:
        if set(self.moves) != set(REQUEST_MOVES):
            raise ValueError(f"board_room.request.moves needs exactly {list(REQUEST_MOVES)}")
        return self


class AsksBalance(_Frozen):
    energy: int = Field(ge=0)
    needs: dict[str, float]  # ask -> score needed
    months: dict[str, int]  # ask -> months a yes runs
    cooldown: int = Field(ge=1)  # months before the same question again after a no
    ipo_ease: float = Field(ge=0)  # points an agreed window takes off the IPO line

    @model_validator(mode="after")
    def _check(self) -> AsksBalance:
        if set(self.needs) != set(ASK_KINDS) or set(self.months) != set(ASK_KINDS):
            raise ValueError(f"board_room.ask needs and months cover exactly {list(ASK_KINDS)}")
        return self


class BoardRoomBalance(_Frozen):
    expect: ExpectationsBalance
    decide: DecisionsBalance
    request: RequestsBalance
    ask: AsksBalance
