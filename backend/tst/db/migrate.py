"""Run TST's Alembic migrations against one save file (ADR-0004 section 3): sim-core's
`simcore_db.migrate.Migrator` (M56, SC-3) with TST's migrations folder, save suffix and fsync
switch. A save written by a newer build is refused by sim-core's migrator (0.5, from M57r-B,
review 10 item 34) with `simcore.kernel.errors.SaveTooNewError` (M67r-A: TST's copy is gone)."""

from __future__ import annotations

import logging
from typing import Final

from simcore_db.migrate import Migrator

from tst.config import BACKEND_DIR
from tst.db.backup import SAVE_SUFFIX
from tst.db.session import SYNC_ENV

log = logging.getLogger(__name__)

MIGRATIONS_DIR: Final = BACKEND_DIR / "migrations"


class TstMigrator(Migrator):
    def head_revision(self) -> str:
        """Through this module's `head_revision`, as before M56 (callers and tests replace it)."""
        return head_revision()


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
