"""Stream `vehicles` (id 63, ADR-0013): the one place M38 draws.

Keys (families): `(0, text_key(region))` a region's EV-share speed (at `vehicles.start`) and, each
December from it, `(0, text_key(region), text_key(level))` its approval of a level; `(0,
text_key("learning_rate"))` the game-wide learning rate (drawn once, at `vehicles.start`); `(1,
product_id, text_key(region))` a product's autonomy incidents in a region in a month (M67r-A: the
region's and level's positions and the region count were the keys); `(2, facility)` a cell plant's
overrun at its order and its yield noise in later months; `(3, *rival key)` a rival's December model
refresh; `(4, facility)` a vehicle plant's monthly yield noise."""

from __future__ import annotations

from typing import Final

import numpy as np

from tst.sim.rng import RngFactory, text_key

WORLD, INCIDENT, CELL_PLANT, RIVAL, PLANT = 0, 1, 2, 3, 4  # tunable-exempt: key families
LEARNING_KEY: Final = text_key("learning_rate")  # (0, LEARNING_KEY): the game-wide learning rate
STREAM: Final = "vehicles"


def gen(rng: RngFactory, turn: int, family: int, *key: int) -> np.random.Generator:
    return rng.stream(turn, "vehicles", family, *key)
