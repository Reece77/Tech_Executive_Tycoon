"""Stream `talent` (id 81, ADR-0013): the one place M70 draws.

Keys (families): `(0, scout id, person id)` a report's bias and centre offsets, drawn once;
`(1, scout id)` a scout's month of finds; `(2, university key, year)` a university's April
class; `(3, company id, person id, month)` a graduate place's answer; `(4, rival stream key)` a
rival's month of scouting the player's pool. University keys are `tst.sim.rng.text_key`s of
their data keys (M57r-A ruling 3)."""

from __future__ import annotations

from typing import Final

import numpy as np

from tst.sim.rng import RngFactory

BIAS, FINDS, CLASS, PLACE, RIVALS = 0, 1, 2, 3, 4  # tunable-exempt: key families
STREAM: Final = "talent"


def gen(rng: RngFactory, turn: int, family: int, *key: int) -> np.random.Generator:
    return rng.stream(turn, "talent", family, *key)
