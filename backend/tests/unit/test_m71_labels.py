"""M71 sub-task 6: labels (review 12 A51-A56, B15; playtest 7 bugs 26 and 27).

Raw keys and statuses on screen ("crl", "rest_of_east_asia", "usb_c vs lightning", "investor
director at first_round"), a deal priced two ways ("$2,158,127,873.81" in search, "$2.2B" in the
feed), mobile subscribers counted as businesses, and "About 1 more builder reach full speed".
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tst.api.labels import format_label, news_text, status_label
from tst.api.product_views import CONSUMER_SEGMENTS
from tst.api.routers.meetings import _organisation
from tst.loader import LoadedData

FRONTEND = Path(__file__).resolve().parents[3] / "frontend" / "src"


@pytest.mark.parametrize(
    ("key", "words"),
    [
        ("crl", "Complete response letter"),
        ("submitted", "Submitted"),
        ("in_development", "In development"),
    ],
)
def test_statuses_read_as_words(key: str, words: str) -> None:
    assert status_label(key).startswith(words)


def test_formats_read_as_words() -> None:
    assert (format_label("usb_c"), format_label("lightning")) == ("USB-C", "Lightning")
    assert format_label("Contest 3 A") == "Contest 3 A"  # generated formats are words already


def test_one_deal_reads_one_way() -> None:
    text = "Acme bought Beta for $2,158,127,873.81; a fee of $640,123.00 and -$25,165,684.81"
    assert news_text(text) == "Acme bought Beta for $2.2B; a fee of $640.1k and -$25.2M"
    assert news_text("no money here") == "no money here"


def test_a_directors_fund_by_name(loaded: LoadedData) -> None:
    assert _organisation("first_round", loaded) == "First Round Capital"
    assert _organisation("independent", loaded) == "independent"
    assert _organisation(None, loaded) is None


def test_people_segments_count_users() -> None:
    assert {"consumer", "telecom_consumer", "bank_consumer", "viewers"} <= CONSUMER_SEGMENTS
    assert not {"smb", "enterprise", "telecom_business", "bank_business"} & CONSUMER_SEGMENTS


# Raw fields the screens printed (review 12 A51, B15): each now reads its label field.
RAW = {
    "screens/TelecomScreen.tsx": [r", \{b\.area\}\)", r"refused_in\.join", r"g\.replace\('g'"],
    "screens/GovernmentScreen.tsx": [r"open_to\.join", r"\{mine\.status\}"],
    "screens/PlatformsScreen.tsx": [r"s\.formats\.join", r"\$\{s\.winner\}"],
    "screens/EquipmentScreen.tsx": [r"c\.destinations\.join"],
    "screens/MedicalScreen.tsx": [r"<Badge>\{d\.status\}"],
    "screens/PharmaScreen.tsx": [r"\{p\.status\}</Badge>"],
    "screens/RegulationScreen.tsx": [r"<Badge>\{o\.status\}"],
    "components/ScaleupPanels.tsx": [r"\{p\.status\}</span>"],
    "screens/ExplorationScreen.tsx": [r"humanize\((p\.)?commodity\)", r"humanize\(s\.commodity\)"],
    "screens/WorldNewsScreen.tsx": [r"wholeAmounts"],
}


@pytest.mark.parametrize("path", sorted(RAW))
def test_screens_print_labels_not_keys(path: str) -> None:
    text = (FRONTEND / path).read_text()
    for pattern in RAW[path]:
        assert not re.search(pattern, text), f"{path}: {pattern}"
