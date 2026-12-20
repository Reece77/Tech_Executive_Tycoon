"""The tutorial campaign, first-unlock cards and the help level (M65).

- `/api/tutorial`: the chapters, which are open (chapter 1, or the one before completed) and
  the tutorial's own achievements, from the app-wide results file (M51, 63.3), where a
  chapter's verdict is kept under its "tutorial/<key>" key like any scenario's;
- `/api/saves/{id}/tutorial`: a tutorial save's chapter, its steps ticked from state and the
  coach's line (written text from tutorial.yaml, never the LLM);
- `/api/saves/{id}/cards`: the first-unlock cards (a guided game shows each once; Guides
  replays them; an expert game shows none);
- `/api/saves/{id}/help-level`: guided or expert, chosen at New game, changeable in Settings.

Read-only for the game: nothing here changes a save."""

from __future__ import annotations

from itertools import pairwise
from pathlib import Path
from typing import Final

from fastapi import APIRouter
from sqlalchemy import select

from tst.api.deps import DataDep, SettingsDep
from tst.api.routers.game import _path
from tst.api.routers.saves import ERRORS
from tst.api.schemas.tutorial import (
    CardOut,
    CardsOut,
    CardsSeenIn,
    ChapterOut,
    HelpLevelIO,
    TutorialAchievementOut,
    TutorialOut,
    TutorialSaveOut,
    TutorialStepOut,
)
from tst.db import repository
from tst.db import unlocks as unlocks_db
from tst.db.models import ConversationRow
from tst.db.state_io import has_table
from tst.loader import LoadedData
from tst.onboarding_cards import CONVERSATIONS, card_keys, label_of, load_cards
from tst.profile import results as kept
from tst.sim import unlocks
from tst.sim.calendar import format_turn, ym_to_turn
from tst.sim.modes import tutorial
from tst.sim.modes.scenarios import deadline_turn
from tst.sim.modes.tutorial_config import TUTORIAL_PREFIX, TutorialAchievement, TutorialChapter
from tst.ui_settings import level_of, load_ui, mark_cards_seen, set_level

router = APIRouter(tags=["tutorial"])
CARD_MONTHS: Final = 3  # a card shows if its system opened within this many months (M65)


def completed_chapters(save_dir: Path) -> set[str]:
    """Chapter keys ("tutorial/<key>") completed in any save: a success in the results file."""
    stored = kept.load(save_dir)
    return {
        key
        for key, records in stored.items()
        if key.startswith(TUTORIAL_PREFIX)
        and any(isinstance(r, dict) and r.get("result") == "success" for r in records.values())
    }


def _achievement(a: TutorialAchievement, earned: bool) -> TutorialAchievementOut:
    return TutorialAchievementOut(
        key=a.key, label=a.label, description=a.description, earned=earned
    )


def _before(data: LoadedData) -> dict[str, str]:
    """Each chapter's key -> the key of the chapter before it."""
    chapters = data.game_data.tutorial
    return {ch.key: prev.key for prev, ch in pairwise(chapters)}


def chapter_out(
    ch: TutorialChapter,
    number: int,
    done: set[str],
    before: dict[str, str],
    ticks: dict[str, bool] | None = None,
) -> ChapterOut:
    return ChapterOut(
        key=ch.key.removeprefix(TUTORIAL_PREFIX),
        number=number,
        label=ch.label,
        description=ch.description,
        year=ch.year,
        goal=ch.goal.text,
        deadline_label=format_turn(ym_to_turn(*ch.deadline)),
        steps=[
            TutorialStepOut(
                key=s.key,
                text=s.text,
                hint=s.hint,
                screen=s.screen,
                path=s.path,
                done=None if ticks is None else ticks.get(s.key, False),
            )
            for s in ch.steps
        ],
        unlocked=True,  # M71: every chapter plays alone
        completed=ch.key in done,
        achievement=_achievement(ch.achievement, ch.key in done),
    )


def chapter_unlocked(data: LoadedData, save_dir: Path, key: str) -> bool:
    """M71 (playtest 7, card 1): every chapter can be played alone, as the tutorial's card
    says; completing one still suggests the next (`next_chapter`)."""
    del data, save_dir, key
    return True


@router.get("/api/tutorial", response_model=TutorialOut, operation_id="getTutorial")
def get_tutorial(settings: SettingsDep, data: DataDep) -> TutorialOut:
    """The five chapters, which are open, and the tutorial's achievements."""
    done = completed_chapters(settings.resolved_save_dir())
    before = _before(data)
    chapters = [
        chapter_out(c, i, done, before) for i, c in enumerate(data.game_data.tutorial, start=1)
    ]
    graduate = data.game_data.tutorial_graduate
    assert graduate is not None
    return TutorialOut(
        chapters=chapters,
        graduate=_achievement(graduate, all(c.completed for c in chapters)),
    )


@router.get(
    "/api/saves/{save_id}/tutorial",
    response_model=TutorialSaveOut,
    responses=ERRORS,
    operation_id="getSaveTutorial",
)
def get_save_tutorial(save_id: str, settings: SettingsDep, data: DataDep) -> TutorialSaveOut:
    """The save's chapter: its steps ticked from state, the coach's line and the verdict."""
    with repository.read_session(_path(settings, save_id)) as session:
        state = repository.read_state(session)
    got = tutorial.steps(state, data.balance, data.game_data)
    if got is None or state.mode is None:
        return TutorialSaveOut(in_tutorial=False)
    ch, ticks = got
    keys = [c.key for c in data.game_data.tutorial]
    number = keys.index(ch.key) + 1
    done = completed_chapters(settings.resolved_save_dir())
    after = tutorial.next_chapter(data.game_data, ch.key)
    rival = tutorial.rival_of(state, data.game_data)
    result = state.mode.result
    guided = level_of(load_ui(settings.resolved_save_dir()), save_id) == "guided"
    return TutorialSaveOut(
        in_tutorial=True,
        chapter=chapter_out(ch, number, done, _before(data), {t.step.key: t.done for t in ticks}),
        intro=ch.intro,
        # expert: the steps and the verdict stay, the coach is silent (M65 design 5)
        coach=tutorial.coach_line(ch, ticks) if result is None and guided else None,
        months_left=max(0, deadline_turn(ch) - state.turn + 1),
        result=result,
        next_chapter=after.key.removeprefix(TUTORIAL_PREFIX) if after is not None else None,
        next_label=after.label if after is not None else None,
        rival_name=state.company(rival.company_id).name if rival is not None else None,
    )


# --- First-unlock cards ----------------------------------------------------------------------


@router.get(
    "/api/saves/{save_id}/cards", response_model=CardsOut, responses=ERRORS, operation_id="getCards"
)
def get_cards(save_id: str, settings: SettingsDep, data: DataDep) -> CardsOut:
    """Every card, and those to show now: in a game whose player chose Guided, a system
    announced in the last three months whose card was never shown, and conversations after
    the first one."""
    ui = load_ui(settings.resolved_save_dir())
    level = level_of(ui, save_id)
    # Cards follow a level the player chose (New game, Settings). A save made before M65 or by
    # a tool keeps M29's guidance and shows none until a level is set: a card is a modal, and
    # an unasked-for one would stand in front of whatever the player came to the save to do.
    chosen = save_id in ui.onboarding.levels
    seen = set(ui.onboarding.cards_seen.get(save_id, ()))
    with repository.read_session(_path(settings, save_id)) as session:
        state = repository.read_state(session)
        announced = unlocks_db.announced(session, state.player.id)
        talked = has_table(session, ConversationRow) and (
            session.scalars(select(ConversationRow.id).limit(1)).first() is not None
        )
    now = unlocks.conditions(state, data.balance, data.game_data)
    texts = load_cards(settings.data_dir).cards
    cards: list[CardOut] = []
    pending: list[CardOut] = []
    for key in card_keys():
        t = texts[key]
        system = key != CONVERSATIONS
        reason = now.get(key) if system else None
        is_open = (key in now or key in announced) if system else talked
        card = CardOut(
            key=key,
            label=label_of(key),
            what=t.what,
            why=t.why,
            reason=reason if reason != "always" else None,
            first_step=t.first_step,
            explain=t.explain,
            explain_where=t.explain_where,
            guide=key if system else None,
            unlocked=is_open,
        )
        cards.append(card)
        if level != "guided" or not chosen or key in seen or not is_open:
            continue
        fresh = (
            key in announced and announced[key].turn >= state.turn - CARD_MONTHS
            if system
            else talked
        )
        if fresh:
            pending.append(card)
    return CardsOut(level=level, pending=pending, cards=cards)


@router.post(
    "/api/saves/{save_id}/cards/seen",
    response_model=CardsOut,
    responses=ERRORS,
    operation_id="markCardsSeen",
)
def cards_seen(save_id: str, body: CardsSeenIn, settings: SettingsDep, data: DataDep) -> CardsOut:
    """Cards the player has read: never shown again unprompted."""
    _path(settings, save_id)  # 404 for an unknown save
    known = set(card_keys())
    mark_cards_seen(settings.resolved_save_dir(), save_id, [k for k in body.keys if k in known])
    return get_cards(save_id, settings, data)


# --- The help level --------------------------------------------------------------------------


@router.get(
    "/api/saves/{save_id}/help-level",
    response_model=HelpLevelIO,
    responses=ERRORS,
    operation_id="getHelpLevel",
)
def get_help_level(save_id: str, settings: SettingsDep) -> HelpLevelIO:
    _path(settings, save_id)
    return HelpLevelIO(level=level_of(load_ui(settings.resolved_save_dir()), save_id))


@router.put(
    "/api/saves/{save_id}/help-level",
    response_model=HelpLevelIO,
    responses=ERRORS,
    operation_id="setHelpLevel",
)
def put_help_level(save_id: str, body: HelpLevelIO, settings: SettingsDep) -> HelpLevelIO:
    """Guided (cards, Getting started, the coach) or expert (none of them; Guides and Explain
    stay). UI state beside the saves, never in one."""
    _path(settings, save_id)
    set_level(settings.resolved_save_dir(), save_id, body.level)
    return body
