"""Display labels for the keys the API sends (M66 sub-task 4, audit finding 7): a region's,
a country's or bloc's, read from the game data the engine already uses, so screens show
"North America" and "China", never `north_america` or `china`. Plain data only; nothing here
reads a hidden value."""

from __future__ import annotations

import re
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


# M71 (review 12 A51, B15): statuses the API sends, in words. One table for every screen's
# badge; a status missing here falls back to humanize().
STATUS_LABELS: dict[str, str] = {
    "in_development": "In development",
    "live": "Live",
    "sunset": "Sunset",
    "retired": "Retired",
    "active": "Active",
    "ready": "Ready to file",
    "failed": "Failed",
    "stopped": "Stopped",
    "marketed": "Marketed",
    "withdrawn": "Withdrawn",
    "out": "Licensed out",
    "review": "In review",
    "approved": "Approved",
    "crl": "Complete response letter (not approved yet)",
    "open": "Open",
    "appealing": "Under appeal",
    "spun_off": "Spun off",
    "sold": "Sold",
    "overturned": "Overturned",
    "lapsed": "Lapsed",
    "submitted": "Submitted",
    "won": "Won",
    "lost": "Lost",
    "disqualified": "Disqualified",
    "pending": "Pending",
    "declined": "Declined",
    "expired": "Expired",
}


def status_label(key: str) -> str:
    return STATUS_LABELS.get(key, humanize(key))


# Standards' historical formats (platforms.yaml names them by key; generated contests' formats
# are already words).
FORMAT_LABELS: dict[str, str] = {
    "usb_c": "USB-C",
    "lightning": "Lightning",
    "qi": "Qi",
    "pma": "PMA",
}


def format_label(key: str) -> str:
    return FORMAT_LABELS.get(key, key)


_CENTS_AMOUNT = re.compile(r"(-?)\$([\d,]+)\.(\d{2})\b")


def _short(cents: int) -> str:
    """The front end's formatMoneyShort: $2.2B, $25.2M, $640k, $900 (one decimal, no ".0")."""
    sign = "-" if cents < 0 else ""
    d = abs(cents) / 100
    for size, suffix in ((1_000_000_000, "B"), (1_000_000, "M"), (1_000, "k"), (1, "")):
        if d >= size or size == 1:
            text = f"{d / size:.1f}".removesuffix(".0")
            return f"{sign}${text}{suffix}"
    raise AssertionError("unreachable")


def news_text(message: str) -> str:
    """M71 (review 12 A53): the engine writes a deal's price to the cent ("$25,165,684.81");
    the feed and search show it once, in the short form ("$25.2M"), so one deal reads one way
    and the front end parses nothing."""
    return _CENTS_AMOUNT.sub(
        lambda m: _short(int(f"{m.group(1)}{m.group(2).replace(',', '')}{m.group(3)}")),
        message,
    )
