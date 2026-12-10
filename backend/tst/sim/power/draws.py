"""Stream `power` (id 60, ADR-0013): the one place M32 draws.

Keys (families): `(0, text_key(region), 0)` a region's grid outage this month and `(0,
text_key(region), 1)` its yearly path (January after 2025); `(1, facility)` a plant's overrun in
its order month and its forced-outage draw in later months; `(2, entry)` a queued project's
connection; `(3, text_key(plant type))` the game-wide learning rates and SMR era; `(4,
text_key(chain company key))` a rival producer's December plant decision. M67r-A (F42): the
region's, the plant type's and the chain company's positions were the keys."""

from __future__ import annotations

import numpy as np

from tst.sim.rng import RngFactory


def gen(rng: RngFactory, turn: int, family: int, *key: int) -> np.random.Generator:
    return rng.stream(turn, "power", family, *key)
