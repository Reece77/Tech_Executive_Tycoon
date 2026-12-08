"""Display labels for the keys the API sends (M66 sub-task 4, audit finding 7): a region's,
a country's or bloc's, read from the game data the engine already uses, so screens show
"North America" and "China", never `north_america` or `china`. Plain data only; nothing here
reads a hidden value."""

from __future__ import annotations

from collections.abc import Iterable

from tst.api.schemas.common import KeyLabelOut
from tst.sim.data_models import GameData
from tst.sim.geopolitics.world import BLOC_LABELS


def humanize(key: str) -> str:
    """The last resort for a key no data file labels: words, first letter capital."""
    text = key.replace("_", " ").strip()
    return text[:1].upper() + text[1:]


def region_label(data: GameData, key: str) -> str:
    """regions.yaml's label for a region key."""
    return next((r.label for r in data.regions if r.key == key), humanize(key))


def region_labels(data: GameData, keys: Iterable[str]) -> list[str]:
    return [region_label(data, k) for k in keys]


def region_options(data: GameData, keys: Iterable[str]) -> list[KeyLabelOut]:
    return [KeyLabelOut(key=k, label=region_label(data, k)) for k in keys]


def country_label(data: GameData, key: str) -> str:
    """countries.yaml's label for a country key (its plain copy when geopolitics is off), or a
    bloc's words for a bloc key (`china` is both, and means the country)."""
    if data.countries is not None:
        found = next((c.label for c in data.countries.countries if c.key == key), None)
        if found is not None:
            return found
    if data.places is not None:
        place = data.places.place(key)
        if place is not None:
            return place.label
    return BLOC_LABELS.get(key, humanize(key))
