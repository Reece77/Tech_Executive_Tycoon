"""First-unlock cards (M65): `data/unlock_cards.yaml`, one per system that unlocks
(`tst.sim.unlocks.SYSTEMS` not always open) and one for conversations. UI text, like the
glossary: validated when the API starts, not hashed into saves, never read by the simulation."""

from __future__ import annotations

from functools import cache
from pathlib import Path
from typing import Final

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from tst.sim import unlocks

CARDS_FILE: Final = "unlock_cards.yaml"
CONVERSATIONS: Final = "conversations"  # not a side-bar system: the first conversation
TEXT_MAX: Final = 200  # characters a line: one screen, plain words


class Card(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    what: str = Field(min_length=1, max_length=TEXT_MAX)
    why: str = Field(min_length=1, max_length=TEXT_MAX)
    first_step: str = Field(min_length=1, max_length=TEXT_MAX)
    explain: str | None = None  # a company-scope Explain metric (tst/advisor/metrics.py)
    explain_where: str = Field(min_length=1, max_length=TEXT_MAX)


def card_keys() -> tuple[str, ...]:
    """Every key that must have a card: the systems that unlock, then conversations."""
    return (*(s.key for s in unlocks.SYSTEMS if not s.always), CONVERSATIONS)


class CardsFile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    cards: dict[str, Card]

    @model_validator(mode="after")
    def _every_system(self) -> CardsFile:
        from tst.advisor.metrics import METRICS

        wanted = set(card_keys())
        if missing := sorted(wanted - set(self.cards)):
            raise ValueError(f"no first-unlock card for {missing}")
        if extra := sorted(set(self.cards) - wanted):
            raise ValueError(f"cards for no system: {extra}")
        for key, card in self.cards.items():
            m = METRICS.get(card.explain) if card.explain is not None else None
            if card.explain is not None and (m is None or m.scope != "company"):
                raise ValueError(f"card {key!r}: {card.explain!r} is no company Explain metric")
        return self


@cache
def load_cards(data_dir: Path) -> CardsFile:
    raw = yaml.safe_load((data_dir / CARDS_FILE).read_text(encoding="utf-8"))
    return CardsFile.model_validate(raw)


def label_of(key: str) -> str:
    return "Conversations" if key == CONVERSATIONS else unlocks.BY_KEY[key].label
