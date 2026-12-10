"""Stream `robotics` (id 66, ADR-0013): the one place M39 draws.

Keys (families): `(0, text_key(region), year)` a region's installations growth for a year after
2025 (drawn each January from `robotics.start`), and `(0, text_key("home_window"))` the home
humanoid window (drawn once, at the era's arrival); `(1, zone_id, text_key(city))` a robotaxi
zone's incidents in a month and `(1, zone_id, text_key("contest"))` a contested incident's
extension; `(2, text_key(region), zone_id)` a zone's permit decision in a month; `(3,
text_key(operator))` a rival operator's December entry into a new city (2026+). M67r-A (F42):
the region's, city's and operator's positions and the region and city counts were the keys."""

from __future__ import annotations

from typing import Final

import numpy as np

from tst.sim.rng import RngFactory, text_key

WORLD, INCIDENT, APPROVAL, RIVAL = 0, 1, 2, 3  # tunable-exempt: key families
HOME_WINDOW_KEY: Final = text_key("home_window")  # (0, HOME_WINDOW_KEY): the home window
CONTEST_KEY: Final = text_key("contest")  # (1, zone_id, CONTEST_KEY): a contest's extension
STREAM: Final = "robotics"


def gen(rng: RngFactory, turn: int, family: int, *key: int) -> np.random.Generator:
    return rng.stream(turn, "robotics", family, *key)


def incident_city_key(city: str) -> int:
    """The last key part of a robotaxi zone's monthly incidents, `(1, zone_id, this)`: the
    city's data key through text_key (M67r-A, review 10), never its position in robotics.yaml."""
    return text_key(city)
