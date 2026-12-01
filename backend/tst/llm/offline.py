"""The two adapters that never call a network (ADR-0005 section 1): sim-core's
`simcore_llm.offline` (M56, SC-3), with TST's mock answers.

TemplateAdapter returns each prompt's template answer unchanged. MockLLMAdapter (tests only)
returns the template draft with "[mock]" ahead of its title, or scripted drafts in order when
given some, and reports token counts so the budget meter can be exercised without a network.
TST's COO answers deterministically (M7b) and its explanations are marked (M25)."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from simcore_llm import offline as _core
from simcore_llm.offline import CHARS_PER_TOKEN, MOCK_MODEL, TemplateAdapter

from tst.llm.base import ConversationPrompt, EventPrompt

__all__ = ["CHARS_PER_TOKEN", "MOCK_MODEL", "MockLLMAdapter", "TemplateAdapter", "mock_coo_answer"]


def mock_coo_answer(user: str) -> str:
    """A deterministic COO answer (M7b): the first briefing line, marked as the mock's."""
    lines = [ln[2:] for ln in user.splitlines() if ln.startswith("- ")]
    first = lines[0] if lines else "Nothing urgent."
    return f"[mock] Looking at the numbers you gave me, the first thing I would watch: {first}"


class MockLLMAdapter(_core.MockLLMAdapter):
    """Deterministic stand-in for Claude (sim-core's), answering TST's COO with
    `mock_coo_answer` and marking its explanations (M25)."""

    def __init__(
        self,
        script: Sequence[dict[str, Any] | None]
        | Callable[[EventPrompt], dict[str, Any] | None] = (),
        model: str = MOCK_MODEL,
        conversation: Callable[[ConversationPrompt], dict[str, Any] | str | None] | None = None,
    ) -> None:
        super().__init__(
            script,
            model,
            conversation,
            text={"coo": mock_coo_answer},
            marked_text_kinds=frozenset({"explain"}),
        )
