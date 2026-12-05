"""Rival Intelligence (M62, docs/formulas.md 67.6): what the player's analysts make of each
strategic rival. Observed moves, statements and a guess only: never the true archetype, a
switch draw or a relation score (CLAUDE.md section 8)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from tst.api.schemas.rivals import RivalMoveOut


class RivalStatementOut(BaseModel):
    turn: int
    date_label: str
    speaker: str
    text: str


class IntelRivalOut(BaseModel):
    company_id: int
    name: str
    category_label: str | None = Field(description="Its core category (most customers)")
    is_startup: bool
    guess: str | None = Field(
        description="The analysts' guess at its strategy; None: too few moves"
    )
    guess_label: str | None
    confidence: str | None = Field(description="low, medium or high")
    moves_read: int = Field(description="Observed moves the guess read (67.6's window)")
    stance: str = Field(description="hostile, cool, neutral, warm or allied, from observed events")
    stance_events: list[str] = Field(description="The observed events behind the stance")
    recent_moves: list[RivalMoveOut]
    statements: list[RivalStatementOut]


class StrategyOut(BaseModel):
    key: str
    label: str


class IntelligenceOut(BaseModel):
    analysts: int = Field(description="Staff whose strategy skill the guess reads (at most 3)")
    window_months: int
    strategies: list[StrategyOut] = Field(description="Every strategy a guess may name")
    rivals: list[IntelRivalOut]
