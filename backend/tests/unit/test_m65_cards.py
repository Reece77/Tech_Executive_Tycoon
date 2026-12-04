"""M65: a first-unlock card for every system that unlocks, and the file refuses gaps."""

from __future__ import annotations

import pytest
import yaml
from pydantic import ValidationError

from tst.config import get_settings
from tst.onboarding_cards import CARDS_FILE, CardsFile, card_keys, load_cards
from tst.sim import unlocks


def test_every_unlocking_system_has_a_card() -> None:
    cards = load_cards(get_settings().data_dir).cards
    for system in unlocks.SYSTEMS:
        if not system.always:
            assert system.key in cards, system.key
    assert "conversations" in cards
    assert set(cards) == set(card_keys())


def test_a_missing_or_stray_card_is_refused() -> None:
    raw = yaml.safe_load((get_settings().data_dir / CARDS_FILE).read_text(encoding="utf-8"))
    without = {k: v for k, v in raw["cards"].items() if k != "telecom"}
    with pytest.raises(ValidationError, match="telecom"):
        CardsFile.model_validate({"cards": without})
    stray = {**raw["cards"], "teleportation": raw["cards"]["telecom"]}
    with pytest.raises(ValidationError, match="teleportation"):
        CardsFile.model_validate({"cards": stray})
    bad = {**raw["cards"], "telecom": {**raw["cards"]["telecom"], "explain": "no_such_metric"}}
    with pytest.raises(ValidationError, match="Explain"):
        CardsFile.model_validate({"cards": bad})
