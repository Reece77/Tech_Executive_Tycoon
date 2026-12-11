"""Saved column views (M7b sub-task 5; spec 13: "every table supports saved column views").

`saves/ui_settings.json` sits beside the saves like the LLM settings and is shared across
them: a view saved on one save's People table shows on every save's. It is UI state only,
never written into a save file, and never read by the game. M29 adds the onboarding and
interruption options (formulas.md 42.1-42.4): the API reads `stop_on` to decide whether open
major events stop the player's Continue; the simulation never sees it.
"""

from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, model_validator

log = logging.getLogger(__name__)

SETTINGS_FILE = "ui_settings.json"
DEFAULT_VIEW = "Default"  # built in: every column, no sort; it cannot be saved or deleted
MAX_VIEWS = 20  # saved views per table
NAME_MAX = 40  # characters in a view name
TABLE_ID = r"^[a-z][a-z0-9_.-]{0,63}$"


class SortKey(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    desc: bool = False


class TableView(BaseModel):
    name: str = Field(min_length=1, max_length=NAME_MAX)
    visibility: dict[str, bool] = Field(
        default_factory=dict, description="Column id -> shown; missing columns are shown"
    )
    order: list[str] = Field(default_factory=list, description="Column ids, left to right")
    sort: list[SortKey] = Field(default_factory=list)


class TableViews(BaseModel):
    views: list[TableView] = Field(default_factory=list, max_length=MAX_VIEWS)
    current: str = Field(default=DEFAULT_VIEW, description="The view last used")

    @model_validator(mode="after")
    def _check(self) -> TableViews:
        names = [v.name.strip() for v in self.views]
        if DEFAULT_VIEW in names:
            raise ValueError(f"{DEFAULT_VIEW!r} is built in and cannot be saved")
        if len(set(names)) != len(names):
            raise ValueError("view names must be different")
        if self.current != DEFAULT_VIEW and self.current not in names:
            raise ValueError(f"current view {self.current!r} is not saved")
        return self


type HelpLevel = Literal["guided", "expert"]  # M65: expert shows no cards, coach or checklist
GUIDED: HelpLevel = "guided"


class Onboarding(BaseModel):
    """M29 (42.1-42.4). `stop_on`: the lowest severity that stops Continue and is a holiday's
    default stop; critical always stops, minor never does."""

    show_everything: bool = Field(default=False, description="Turn progressive unlocking off")
    guided_first_year: bool = Field(default=True, description="Show Getting started")
    stop_on: Literal["major", "critical"] = "major"
    # M27a (40.2): a one-off waiting for approval stops a holiday; off, it waits
    stop_for_approvals: bool = True
    dismissed_checklists: list[str] = Field(
        default_factory=list, description="Save ids whose Getting started was dismissed"
    )
    # M65: each save's help level (guided by default) and the first-unlock cards it has shown
    levels: dict[str, HelpLevel] = Field(
        default_factory=dict, description="Save id -> guided or expert (missing: guided)"
    )
    cards_seen: dict[str, list[str]] = Field(
        default_factory=dict, description="Save id -> the first-unlock cards already shown"
    )


class UISettings(BaseModel):
    tables: dict[str, TableViews] = Field(default_factory=dict)
    onboarding: Onboarding = Field(default_factory=Onboarding)


_lock = threading.Lock()


def _write(save_dir: Path, settings: UISettings) -> None:
    save_dir.mkdir(parents=True, exist_ok=True)
    tmp = save_dir / (SETTINGS_FILE + ".tmp")
    tmp.write_text(json.dumps(settings.model_dump(), indent=2) + "\n", encoding="utf-8")
    tmp.replace(save_dir / SETTINGS_FILE)


def load_ui(save_dir: Path) -> UISettings:
    path = save_dir / SETTINGS_FILE
    try:
        return UISettings.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return UISettings()


def save_table(save_dir: Path, table_id: str, views: TableViews) -> UISettings:
    """Replace one table's views; the other tables' stay as they are."""
    with _lock:
        settings = load_ui(save_dir)
        settings.tables[table_id] = views
        _write(save_dir, settings)
    return settings


def save_onboarding(save_dir: Path, onboarding: Onboarding) -> UISettings:
    """Replace the onboarding options; the table views stay as they are (M29)."""
    with _lock:
        settings = load_ui(save_dir)
        kept = settings.onboarding
        settings.onboarding = onboarding.model_copy(
            update={
                "dismissed_checklists": kept.dismissed_checklists,
                "levels": kept.levels,  # M65: per save, set apart
                "cards_seen": kept.cards_seen,
            }
        )
        _write(save_dir, settings)
    return settings


def dismiss_checklist(save_dir: Path, save_id: str) -> UISettings:
    """Hide one save's Getting started checklist for good (42.2)."""
    with _lock:
        settings = load_ui(save_dir)
        if save_id not in settings.onboarding.dismissed_checklists:
            settings.onboarding.dismissed_checklists.append(save_id)
            _write(save_dir, settings)
    return settings


def level_of(settings: UISettings, save_id: str) -> HelpLevel:
    """M65: a save's help level; guided unless set to expert."""
    return settings.onboarding.levels.get(save_id, GUIDED)


def set_level(save_dir: Path, save_id: str, level: HelpLevel) -> UISettings:
    """M65: a save's help level, chosen at New game and changeable in Settings."""
    with _lock:
        settings = load_ui(save_dir)
        settings.onboarding.levels[save_id] = level
        _write(save_dir, settings)
    return settings


def mark_cards_seen(save_dir: Path, save_id: str, keys: list[str]) -> UISettings:
    """M65: first-unlock cards shown once each (replayable from Guides, which marks nothing)."""
    with _lock:
        settings = load_ui(save_dir)
        seen = settings.onboarding.cards_seen.setdefault(save_id, [])
        added = [k for k in keys if k not in seen]
        if added:
            seen.extend(added)
            _write(save_dir, settings)
    return settings


def forget_save(save_dir: Path, save_id: str) -> None:
    """M66 (review 11 #32): a deleted save's help level, seen cards and dismissed checklist go
    with it, so a new game given the same name starts afresh."""
    with _lock:
        settings = load_ui(save_dir)
        o = settings.onboarding
        had = save_id in o.levels or save_id in o.cards_seen or save_id in o.dismissed_checklists
        o.levels.pop(save_id, None)
        o.cards_seen.pop(save_id, None)
        o.dismissed_checklists = [s for s in o.dismissed_checklists if s != save_id]
        if had:
            _write(save_dir, settings)


def copy_save(save_dir: Path, source_id: str, target_id: str) -> None:
    """M66 (review 11 #32): a save made from another (Save as, a restored backup) keeps its help
    level, seen cards and dismissed checklist, so an expert game's copy stays expert."""
    with _lock:
        settings = load_ui(save_dir)
        o = settings.onboarding
        changed = False
        if source_id in o.levels:
            o.levels[target_id] = o.levels[source_id]
            changed = True
        if source_id in o.cards_seen:
            o.cards_seen[target_id] = list(o.cards_seen[source_id])
            changed = True
        if source_id in o.dismissed_checklists and target_id not in o.dismissed_checklists:
            o.dismissed_checklists.append(target_id)
            changed = True
        if changed:
            _write(save_dir, settings)
