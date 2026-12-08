"""Frozen records of M62 (docs/formulas.md 67): a rival's strategy, the relations ledger, the
observed events behind it, price wars and copies under way. GameState holds them in its
`strategy` sub-state (`rival_strategy`).

Hidden (CLAUDE.md section 8): a strategy's archetype, its bad years and every relation's score.
The API and prompts read only moves, statements, news and `RelationEvent`s (what a player could
observe), and the analysts' guess computed from them (67.6)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from tst.sim.hidden import HIDDEN

type RelationKind = Literal[
    "hostile_bid", "poaching", "price_war", "joint_venture", "supply_deal", "licence"
]
RELATION_KINDS: tuple[RelationKind, ...] = (
    "hostile_bid",
    "poaching",
    "price_war",
    "joint_venture",
    "supply_deal",
    "licence",
)


@dataclass(frozen=True, slots=True)
class RivalStrategy:
    """A rival's strategy since `since_turn` (67.1, 67.3). A rival without one holds its 2010
    strategy (rivals.yaml, or its personality's default): only a founding by strategy (67.7)
    and a switch at the yearly review store one."""

    company_id: int
    archetype: str = field(metadata=HIDDEN)  # hidden: a rivals.yaml archetype key
    since_turn: int
    # hidden: bad years running at the last review
    bad_years: int = field(default=0, metadata=HIDDEN)
    reviewed_turn: int | None = None  # the last January it was reviewed
    # hidden: its core category's served share at that review
    share: float | None = field(default=None, metadata=HIDDEN)
    ceo_id: int | None = None  # its CEO at that review (a new one raises the switch chance)


@dataclass(frozen=True, slots=True)
class Relation:
    """The relation between two companies, -100 to +100 (67.5); `a_id` < `b_id`."""

    a_id: int
    b_id: int
    score: float = field(metadata=HIDDEN)  # hidden


@dataclass(frozen=True, slots=True)
class RelationEvent:
    """An observed act between two companies that moved their relation (67.5): a hostile bid,
    a poaching approach, a price war, a joint venture, a supply deal or a licence. `actor_id`
    did it to `other_id`. The player sees the events (news), never the score."""

    turn: int
    actor_id: int
    other_id: int
    kind: RelationKind


@dataclass(frozen=True, slots=True)
class PriceWar:
    """A rival's price war in one segment of its core category (67.4)."""

    company_id: int
    target_id: int  # the company whose lower price started it
    product_id: int
    segment: str
    start_turn: int
    end_turn: int  # last month it runs


@dataclass(frozen=True, slots=True)
class CopyLaunch:
    """A breakout being copied (67.4): the copy launches at `launch_turn`, when its product is
    made (`product_id`, None until then)."""

    company_id: int
    product_id: int | None
    source_product_id: int
    segment: str
    decided_turn: int
    launch_turn: int


@dataclass(frozen=True, slots=True)
class StrategyState:
    """GameState.rival_strategy (M62): every M62 record, each tuple sorted by its key."""

    strategies: tuple[RivalStrategy, ...] = ()  # by company id
    relations: tuple[Relation, ...] = ()  # by (a_id, b_id)
    events: tuple[RelationEvent, ...] = ()  # oldest first
    wars: tuple[PriceWar, ...] = ()  # oldest first
    copies: tuple[CopyLaunch, ...] = ()  # oldest first
