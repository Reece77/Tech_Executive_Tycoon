"""Engine factory for one save file (ADR-0004): sim-core's `simcore_db.session` (M56, SC-3)
with TST's fsync switch, `TST_SQLITE_SYNC` (OFF skips fsync for throwaway saves: the test
suite, M6.0). The engines are shared through sim-core's cache."""

from __future__ import annotations

from pathlib import Path
from typing import Final

from simcore_db import session as _core
from sqlalchemy import Engine

SYNC_ENV: Final = "TST_SQLITE_SYNC"
PRAGMAS: Final = _core.PRAGMAS
make_sessionmaker = _core.make_sessionmaker
forget_engine = _core.forget_engine


def make_engine(path: Path) -> Engine:
    return _core.make_engine(path, SYNC_ENV)


def shared_engine(path: Path) -> Engine:
    return _core.shared_engine(path, SYNC_ENV)
