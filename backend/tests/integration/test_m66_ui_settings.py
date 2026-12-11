"""M66 (review 11 #32): a save's help level, seen cards and dismissed checklist follow the save.

Deleting a save drops them, so a new game reusing the name starts guided with every card unseen;
Save as and a restored backup copy them, so an expert game's copy stays expert."""

from __future__ import annotations

from pathlib import Path

from tst.db import repository
from tst.db import saves as saves_db
from tst.loader import LoadedData
from tst.ui_settings import (
    dismiss_checklist,
    level_of,
    load_ui,
    mark_cards_seen,
    set_level,
)


def _setup(saves: Path, loaded: LoadedData, name: str) -> Path:
    return repository.create_save(
        name, 3, "ex_big_tech_founders", company_name="Ui Co", data=loaded, save_dir=saves
    )


def test_a_copy_keeps_the_level_and_cards_and_a_delete_drops_them(
    tmp_path: Path, loaded: LoadedData
) -> None:
    saves = tmp_path / "saves"
    path = _setup(saves, loaded, "orig")
    sid = saves_db.slug_of(path)
    set_level(saves, sid, "expert")
    mark_cards_seen(saves, sid, ["fabs", "power"])
    dismiss_checklist(saves, sid)

    copy = saves_db.duplicate(path, "Copy")
    ui = load_ui(saves)
    assert level_of(ui, copy.slug) == "expert"
    assert ui.onboarding.cards_seen[copy.slug] == ["fabs", "power"]
    assert copy.slug in ui.onboarding.dismissed_checklists

    saves_db.delete(path)
    ui = load_ui(saves)
    assert level_of(ui, sid) == "guided"
    assert sid not in ui.onboarding.cards_seen
    assert sid not in ui.onboarding.dismissed_checklists
    assert level_of(ui, copy.slug) == "expert", "the copy keeps its own"

    again = _setup(saves, loaded, "orig")
    assert saves_db.slug_of(again) == sid
    ui = load_ui(saves)
    assert level_of(ui, sid) == "guided" and sid not in ui.onboarding.cards_seen


def test_a_restored_backup_keeps_the_level(tmp_path: Path, loaded: LoadedData) -> None:
    saves = tmp_path / "saves"
    path = _setup(saves, loaded, "keep")
    sid = saves_db.slug_of(path)
    set_level(saves, sid, "expert")
    backup = saves_db.back_up(path)
    restored = saves_db.restore(path, backup.backup_id)
    assert level_of(load_ui(saves), restored.slug) == "expert"
