"""Save backups with SQLite's online backup API (ADR-0004 section 5): sim-core's
`simcore_db.backup` (M56, SC-3) for TST's save suffix, `.tst.sqlite`.

Periodic backups (every N turns, the last K kept), manual ones (M29, never pruned) and
pre-migration ones (kept forever) live in `backups/<slug>/` beside the save."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Final

from simcore_db import backup as _core

SAVE_SUFFIX: Final = ".tst.sqlite"
wait = _core.wait
_copy = _core._copy  # the desktop updater copies whole saves the same way (M58)


def slug_of(save_path: Path) -> str:
    return _core.slug_of(save_path, SAVE_SUFFIX)


def backup_dir(save_path: Path) -> Path:
    return _core.backup_dir(save_path, SAVE_SUFFIX)


def periodic_backup_in_background(save_path: Path, turn: int, keep: int) -> threading.Thread:
    return _core.periodic_backup_in_background(save_path, turn, keep, suffix=SAVE_SUFFIX)


def periodic_backups(save_path: Path) -> list[Path]:
    return _core.periodic_backups(save_path, suffix=SAVE_SUFFIX)


def periodic_backup(save_path: Path, turn: int, keep: int) -> Path:
    return _core.periodic_backup(save_path, turn, keep, suffix=SAVE_SUFFIX)


def manual_backup(save_path: Path, turn: int, stamp: str) -> Path:
    return _core.manual_backup(save_path, turn, stamp, suffix=SAVE_SUFFIX)


def pre_migration_backup(save_path: Path, turn: int, revision: str | None) -> Path:
    return _core.pre_migration_backup(save_path, turn, revision, suffix=SAVE_SUFFIX)
