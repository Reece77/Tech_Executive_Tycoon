"""Run TST's Alembic migrations against one save file (ADR-0004 section 3): sim-core's
`simcore_db.migrate.Migrator` (M56, SC-3) with TST's migrations folder, save suffix and fsync
switch. TST adds M57r-B's refusal of a save written by a newer build (review 10 item 34),
until sim-core has it (Reece77/Sim-core#2)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Final

from alembic.script import ScriptDirectory
from simcore_db.migrate import Migrator

from tst.config import BACKEND_DIR
from tst.db.backup import SAVE_SUFFIX
from tst.db.session import SYNC_ENV
from tst.sim.errors import SimError

log = logging.getLogger(__name__)

MIGRATIONS_DIR: Final = BACKEND_DIR / "migrations"


class SaveTooNewError(SimError):
    """M57r-B (review 10 item 34): the save was written by a newer build of the game (its
    schema revision is not one this build knows): it is left untouched, never half-migrated."""

    code = "save_too_new"


class TstMigrator(Migrator):
    def head_revision(self) -> str:
        """Through this module's `head_revision`, as before M56 (callers and tests replace it)."""
        return head_revision()

    def _known(self, revision: str) -> bool:
        try:
            return ScriptDirectory.from_config(self._config()).get_revision(revision) is not None
        except Exception:  # alembic's unknown or ambiguous revision errors
            return False

    def ensure_current(self, save_path: Path) -> Path | None:
        """Upgrade an existing save to head, backing it up first (sim-core's), after refusing a
        save from a newer build. Returns the backup, if any."""
        if self._key(save_path) not in self._at_head:
            current = self.current_revision(save_path)
            if current == self.head_revision():
                self._at_head.add(self._key(save_path))
                return None
            if current is not None and not self._known(current):
                raise SaveTooNewError(
                    f"{save_path.name.split('.')[0]} was made by a newer version of the game: "
                    "update the game to open it"
                )
        return super().ensure_current(save_path)


MIGRATOR: Final = TstMigrator(MIGRATIONS_DIR, suffix=SAVE_SUFFIX, sync_env=SYNC_ENV)


def head_revision() -> str:
    return Migrator.head_revision(MIGRATOR)


current_revision = MIGRATOR.current_revision
is_current = MIGRATOR.is_current
forget = MIGRATOR.forget
upgrade_new = MIGRATOR.upgrade_new
downgrade = MIGRATOR.downgrade
ensure_current = MIGRATOR.ensure_current
_run = MIGRATOR._run
