"""The tutorial campaign, first-unlock cards and the help level (M65). Read-only views of
what the player can see; no hidden value appears here."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class TutorialAchievementOut(BaseModel):
    key: str
    label: str
    description: str
    earned: bool


class TutorialStepOut(BaseModel):
    key: str
    text: str
    hint: str = Field(description="The coach's line while this is the next step")
    screen: str = Field(description="A systems key the step links to")
    path: str | None = Field(
        default=None, description="M71: the route where the step is done, if not the screen's"
    )
    done: bool | None = Field(description="Ticked from the save's state; null outside a save")


class ChapterOut(BaseModel):
    key: str = Field(description="The chapter key, as CreateSaveIn.tutorial takes it")
    number: int
    label: str
    description: str
    year: int
    goal: str
    deadline_label: str
    steps: list[TutorialStepOut]
    unlocked: bool = Field(description="Chapter 1, or the chapter before it completed")
    completed: bool = Field(description="Completed in any save (the results file)")
    achievement: TutorialAchievementOut


class TutorialOut(BaseModel):
    chapters: list[ChapterOut]
    graduate: TutorialAchievementOut


class TutorialSaveOut(BaseModel):
    """A save's tutorial chapter, or `in_tutorial` false."""

    in_tutorial: bool
    chapter: ChapterOut | None = None
    intro: str | None = None
    coach: str | None = Field(default=None, description="The coach's line now")
    months_left: int | None = None
    result: Literal["success", "failure"] | None = None
    next_chapter: str | None = Field(
        default=None, description="The chapter a success unlocks (its key), if any"
    )
    next_label: str | None = None
    rival_name: str | None = Field(default=None, description="Chapter 3's rival, by name")


class CardOut(BaseModel):
    key: str = Field(description="A systems key, or 'conversations'")
    label: str
    what: str
    why: str
    reason: str | None = Field(description="Why it opened, from the unlock (systems only)")
    first_step: str
    explain: str | None = Field(description="A company Explain metric the card opens")
    explain_where: str
    guide: str | None = Field(description="The Guide entry's key (systems only)")
    unlocked: bool


class CardsOut(BaseModel):
    level: Literal["guided", "expert"]
    pending: list[CardOut] = Field(description="Cards to show now, first first (guided only)")
    cards: list[CardOut] = Field(description="Every card, for Guides to replay")


class CardsSeenIn(BaseModel):
    keys: list[str] = Field(min_length=1, max_length=64)


class HelpLevelIO(BaseModel):
    level: Literal["guided", "expert"]
