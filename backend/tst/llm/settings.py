"""LLM settings and the monthly budget meter (ADR-0005 sections 6 and 7): sim-core's
`simcore_llm.settings` (M56, SC-3), with TST's adapters.

Both live next to the saves, not in a save: the budget is real money across every save.
`saves/llm_settings.json` holds the player's choices (adapter, budget, model ids, prices);
`saves/llm_spend.json` holds spend and counts per real calendar month, the only wall-clock
use in the game. The API key comes from the environment (`ANTHROPIC_API_KEY`, `.env`) and is
never stored or returned.
"""

from __future__ import annotations

from simcore_llm import settings as _core
from simcore_llm.offline import MockLLMAdapter as _CoreMock
from simcore_llm.settings import (
    MICRO,
    SETTINGS_FILE,
    SPEND_FILE,
    AdapterChoice,
    ConversationMode,
    LLMSettings,
    ModelPrice,
    MonthSpend,
    add_spend,
    load_settings,
    month_key,
    month_spend,
    reset_date,
    save_settings,
)

from tst.llm.anthropic_adapter import STORY_TEXT_KINDS
from tst.llm.base import LLMAdapter
from tst.llm.offline import MockLLMAdapter

__all__ = [
    "MICRO",
    "SETTINGS_FILE",
    "SPEND_FILE",
    "AdapterChoice",
    "ConversationMode",
    "LLMSettings",
    "ModelPrice",
    "MonthSpend",
    "active_adapter",
    "add_spend",
    "load_settings",
    "month_key",
    "month_spend",
    "reset_date",
    "save_settings",
]


def active_adapter(
    settings: LLMSettings, api_key: str | None, forced: str | None = None
) -> LLMAdapter:
    """The adapter in use: `forced` (TST_LLM_ADAPTER; tests set "mock") wins; Claude only
    with a key; otherwise templates (ADR-0005: fully playable offline). The mock is TST's."""
    adapter = _core.active_adapter(settings, api_key, forced, story_text_kinds=STORY_TEXT_KINDS)
    return MockLLMAdapter() if type(adapter) is _CoreMock else adapter
