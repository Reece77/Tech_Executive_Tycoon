"""Log items produced by turns and actions. The player company's templated items become
inbox items when persisted (M1b)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

type LinkKind = Literal[
    "person",
    "candidate",
    "search",
    "product",
    "finance",
    "rival",
    "rankings",
    "group",
    "exploration",
    "mine",
    "refinery",
    "fab",
    "world",  # M22: the World screen
    "automation",  # M27a: the Automation screen (the digest)
    "platforms",  # M31: the Platforms screen
    "regulation",  # M34: the Regulation screen
    "equipment",  # M33: the Equipment screen
    "medical",  # M41: the Medical screen
    "pharma",  # M42: the Pharma screen
    "studio",  # M55: the Studio screen's title
    "shortlist",  # M70: the Shortlist screen
    "universities",  # M70: the Universities screen
    "training",  # M70: the Training screen
]  # rival: M14 and M14b; rankings: the Rankings screen (M15r addendum b); group: M16;
# exploration: the Exploration screen's project (M18); mine: the Mines screen's mine (M19);
# refinery: the Refineries screen's plant (M20); fab: the Fabs screen's fab (M21)
type ParamValue = str | int


@dataclass(frozen=True, slots=True)
class LogItem:
    turn: int
    company_id: int | None
    kind: str
    message: str
    template: str | None = None  # inbox_templates.yaml key; None = turn log only
    params: tuple[tuple[str, ParamValue], ...] = ()  # names ending _cents render as money
    link_kind: LinkKind | None = None
    link_id: int | None = None
    in_digest: bool = False  # M27a (40.4): from an automated area; the digest links to it


def inbox_item(
    turn: int,
    company_id: int,
    template: str,
    *,
    link_kind: LinkKind | None = None,
    link_id: int | None = None,
    **params: ParamValue,
) -> LogItem:
    """A log item that becomes an inbox entry for the player company."""
    return LogItem(
        turn=turn,
        company_id=company_id,
        kind=template,
        message=", ".join(f"{k}={v}" for k, v in sorted(params.items())),
        template=template,
        params=tuple(sorted(params.items())),
        link_kind=link_kind,
        link_id=link_id,
    )
