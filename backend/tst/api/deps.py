"""FastAPI dependencies. Tests override these with app.dependency_overrides."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from dataclasses import replace
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import Depends, Request

from tst.config import Settings, get_settings
from tst.loader import LoadedData, load_all
from tst.sim.wages import dated


@lru_cache(maxsize=4)
def _load(data_dir: str) -> LoadedData:
    return load_all(Path(data_dir))


def get_data(request: Request, settings: Annotated[Settings, Depends(get_settings)]) -> LoadedData:
    """The base data, or for a route on a save started with a mod (M25), the base files
    with that save's own overlay copy: a save always plays with the data it began with."""
    base = _load(str(settings.data_dir))
    save_id = request.path_params.get("save_id")
    if not save_id:
        return base
    from tst.db.backup import SAVE_SUFFIX
    from tst.mods.store import data_for_save

    path = settings.resolved_save_dir() / f"{save_id}{SAVE_SUFFIX}"
    return dated_for_save(path, data_for_save(path, settings.data_dir, base))


def dated_for_save(path: Path, loaded: LoadedData) -> LoadedData:
    """M72: the data with the salary bands of the save's current month (tst/sim/wages.py), so
    a view shows the market rates the next action and turn use."""
    turn = save_turn(path)
    if turn is None:
        return loaded
    game_data = dated(loaded.game_data, loaded.balance, turn)
    return loaded if game_data is loaded.game_data else replace(loaded, game_data=game_data)


def save_turn(path: Path) -> int | None:
    """The save's current month from save_meta, read directly, or None (no save yet)."""
    if not path.is_file():
        return None
    try:
        with closing(sqlite3.connect(f"file:{path}?mode=ro", uri=True)) as conn:
            row = conn.execute("SELECT current_turn FROM save_meta WHERE id = 1").fetchone()
    except sqlite3.Error:
        return None
    return int(row[0]) if row is not None else None


SettingsDep = Annotated[Settings, Depends(get_settings)]
DataDep = Annotated[LoadedData, Depends(get_data)]
