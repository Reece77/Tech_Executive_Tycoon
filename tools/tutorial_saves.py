"""Build the tutorial's prepared saves (M65): one save per chapter, each from the chapter's own
start (backend/data/tutorial.yaml), made by the same path New game takes for a tutorial chapter,
so every chapter can be played alone. A fixture and demo tool, never used by the game; the game
builds a chapter's start itself when the player picks it. An existing save of a name is replaced.

    uv run --project backend python tools/tutorial_saves.py <save dir> [--seed 1] [--chapter KEY]

Saves are named `tutorial-<chapter key>` (underscores as dashes). With `--play`, each is also
played by M65's sensible script (tst/balance/m65.py) to its verdict in memory and the result
printed, as a check that the prepared start can be won.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent / "backend"


def save_name(key: str) -> str:
    return f"tutorial-{key.replace('_', '-')}"


def build(save_dir: Path, seed: int, chapters: list[str] | None = None) -> list[Path]:
    os.environ.setdefault("TST_LLM_ADAPTER", "mock")
    sys.path.insert(0, str(BACKEND))
    from tst.db import repository
    from tst.loader import load_all
    from tst.sim.modes.scenarios import scenario_spec
    from tst.sim.modes.tutorial_config import TUTORIAL_PREFIX

    data = load_all(BACKEND / "data")
    keys = [c.key.removeprefix(TUTORIAL_PREFIX) for c in data.game_data.tutorial]
    wanted = chapters or keys
    if unknown := sorted(set(wanted) - set(keys)):
        raise SystemExit(f"no tutorial chapter {unknown}; chapters: {', '.join(keys)}")
    save_dir.mkdir(parents=True, exist_ok=True)
    out: list[Path] = []
    for key in wanted:
        ch = next(c for c in data.game_data.tutorial if c.key == TUTORIAL_PREFIX + key)
        name = save_name(key)
        for old in save_dir.glob(f"{name}.tst.sqlite*"):
            old.unlink()
        path = repository.create_save(
            name,
            seed,
            ch.background,
            company_name=ch.label,
            data=data,
            save_dir=save_dir,
            mode=scenario_spec(ch.key, data.game_data),
        )
        out.append(path)
        print(f"{key}: {path}")
    return out


def play(seed: int, chapters: list[str] | None) -> None:
    sys.path.insert(0, str(BACKEND))
    from tst.balance import m65
    from tst.loader import load_all

    loaded = load_all(BACKEND / "data")
    for key in chapters or [c.key.split("/", 1)[1] for c in loaded.game_data.tutorial]:
        run = m65.run_one(loaded, key, seed, "sensible")
        print(f"{key}: {run.result} at turn {run.result_turn}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("save_dir", type=Path)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--chapter", action="append", help="a chapter key (repeatable)")
    parser.add_argument("--play", action="store_true", help="also play each by the script")
    args = parser.parse_args()
    build(args.save_dir, args.seed, args.chapter)
    if args.play:
        play(args.seed, args.chapter)


if __name__ == "__main__":
    main()
