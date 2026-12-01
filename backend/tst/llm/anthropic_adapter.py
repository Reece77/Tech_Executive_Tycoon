"""The Claude adapter (ADR-0005): sim-core's `simcore_llm.anthropic_adapter` (M56, SC-3).

One Messages API call per event, text or conversation turn, with JSON constrained by a schema.
Model ids come from settings: a small model for events, headlines and minutes, a larger one for
storyline steps and TST's story texts: the COO (17.3), Ask why (M25) and the yearly letter
(M43). Never used in tests (they use MockLLMAdapter)."""

from __future__ import annotations

from typing import Final

from simcore_llm import anthropic_adapter as _core

STORY_TEXT_KINDS: Final = frozenset({"coo", "explain", "letter"})


class AnthropicAdapter(_core.AnthropicAdapter):
    def __init__(self, api_key: str, model_events: str, model_story: str) -> None:
        super().__init__(api_key, model_events, model_story, story_text_kinds=STORY_TEXT_KINDS)
