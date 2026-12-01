"""The LLM adapter interface (ADR-0005 section 1): sim-core's `simcore_llm.base` (M56, SC-3).

TST keeps its own kinds of call (`ModelKind`, `TextKind`, `ConversationKind`), its
conversations' move names (M47-M49) and its classify schema, in its own order (passed with each
classify prompt). An adapter turns a prompt into words: an event draft (JSON in the spec 12
shape) or a line of text. It never sees state and never writes it; the event service validates
whatever comes back.
"""

from __future__ import annotations

from typing import Any, Literal

from simcore_llm.base import (
    EVENT_SCHEMA,
    SUGGEST_SCHEMA,
    CallRecord,
    Completion,
    ConversationPrompt,
    EventPrompt,
    LLMAdapter,
    TextPrompt,
    Usage,
)

__all__ = [
    "CLASSIFY_SCHEMA",
    "EVENT_SCHEMA",
    "MEETING_MOVE_NAMES",
    "MOVE_NAMES",
    "SUGGEST_SCHEMA",
    "TALK_MOVE_NAMES",
    "CallRecord",
    "Completion",
    "ConversationKind",
    "ConversationPrompt",
    "EventPrompt",
    "LLMAdapter",
    "ModelKind",
    "TextKind",
    "TextPrompt",
    "Usage",
]

type ModelKind = Literal["events", "story"]
# coo: M7b, 17.3; rival_story: M15b addendum 12; explain: M25 (Ask why); digest: M27a (40.4);
# letter: M43 (the January letter to shareholders)
type TextKind = Literal[
    "headlines",
    "minutes",
    "exit_line",
    "coo",
    "exec_report",
    "rival_story",
    "explain",
    "digest",
    "letter",
]

# M47 (ADR-0023): what a conversation call does. `classify` scores the player's message into
# moves (JSON, CLASSIFY_SCHEMA); `suggest` proposes replies (JSON, SUGGEST_SCHEMA); `reply` words
# the counterpart's decided answer (text).
type ConversationKind = Literal["classify", "suggest", "reply"]

MOVE_NAMES = ("concede", "anchor", "justify", "appeal", "threaten_walk", "package", "close")
# M48 (59): the meetings' moves too; each kind's validator keeps only its own set
MEETING_MOVE_NAMES = (
    "commit",
    "explain",
    "defer",
    "push_back",
    "reaffirm",
    "raise",
    "lower",
    "deflect",
    "promise",
)
# M49 (61): the talks' moves (interviews, crisis conferences, one-to-ones)
TALK_MOVE_NAMES = (
    "bold_claim",
    "measured",
    "apologise",
    "attack_rival",
    "no_comment",
    "take_responsibility",
    "listen",
    "promise_promotion",
    "offer_raise",
    "offer_equity",
    "reassign",
    "push_harder",
    "praise",
    "warn",
)
CLASSIFY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "moves": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "move": {
                        "type": "string",
                        "enum": [*MOVE_NAMES, *MEETING_MOVE_NAMES, *TALK_MOVE_NAMES, "neutral"],
                    },
                    "term": {"type": "integer"},
                    "other": {"type": "integer"},
                    "fact": {"type": "integer"},
                },
                "required": ["move"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["moves"],
    "additionalProperties": False,
}
