"""Inbox: render templated log items for the player company, list them, mark them read,
archive them (M4c). Reading and archiving are UI state: no energy, no game effect, not in
decision_log."""

from __future__ import annotations

import string
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from simcore.kernel.money import format_money
from sqlalchemy import ColumnElement, and_, false, func, not_, or_, select, update
from sqlalchemy.orm import Session

from tst.db.models import InboxItemRow
from tst.sim.data_models import Balance, InboxTemplate
from tst.sim.errors import NotFoundError
from tst.sim.log import LogItem
from tst.sim.state import GameState

MONEY_SUFFIX = "_cents"
ARTICLE_SPEC = "a"  # "{role:a}" renders "a Designer" or "an Account executive"
# Words that start with a vowel letter but a consonant sound, and the reverse.
CONSONANT_SOUND = ("uni", "use", "usu", "eu", "one")
VOWEL_SOUND = ("hour", "honest", "heir")


def indefinite_article(word: str) -> str:
    """'a' or 'an' by the sound of the first word (simple English rules)."""
    lower = word.strip().lower()
    if lower.startswith(VOWEL_SOUND):
        return "an"
    if lower.startswith(CONSONANT_SOUND):
        return "a"
    return "an" if lower[:1] in {"a", "e", "i", "o", "u"} else "a"


class _TemplateFormatter(string.Formatter):
    def format_field(self, value: Any, format_spec: str) -> Any:
        if format_spec == ARTICLE_SPEC:
            text = str(value)
            return f"{indefinite_article(text)} {text}"
        return super().format_field(value, format_spec)


_FORMATTER = _TemplateFormatter()


class UnknownInboxItemError(NotFoundError):
    code = "unknown_inbox_item"


@dataclass(frozen=True, slots=True)
class InboxMessage:
    id: int
    turn: int
    template: str
    title: str
    body: str
    link_kind: str | None
    link_id: int | None
    read: bool
    archived: bool = False
    bookmarked: bool = False  # M10b (23.1)
    in_digest: bool = False  # M27a (40.4)
    event_links: tuple[tuple[int, str], ...] = ()  # (event id, label), M7c


def render(item: LogItem, templates: dict[str, InboxTemplate]) -> tuple[str, str]:
    """Title and body for a templated log item; *_cents parameters are shown as money."""
    assert item.template is not None
    template = templates[item.template]
    params = {
        key: format_money(int(value)) if key.endswith(MONEY_SUFFIX) else value
        for key, value in item.params
    }
    return (
        _FORMATTER.vformat(template.title, (), params),
        _FORMATTER.vformat(template.body, (), params),
    )


def inbox_rows(
    items: Iterable[LogItem],
    player_id: int,
    templates: dict[str, InboxTemplate],
    also: frozenset[int] = frozenset(),
) -> list[InboxItemRow]:
    """Rows for the player company's templated items, in emission order; items for `also`
    (the player's holding company, M16) reach the same inbox."""
    rows = []
    for item in items:
        if item.template is None or (item.company_id != player_id and item.company_id not in also):
            continue
        title, body = render(item, templates)
        rows.append(
            InboxItemRow(
                turn=item.turn,
                company_id=player_id,
                template=item.template,
                title=title,
                body=body,
                link_kind=item.link_kind,
                link_id=item.link_id,
                read=False,
                archived=False,
                bookmarked=False,
                in_digest=item.in_digest,
            )
        )
    return rows


def list_inbox(
    session: Session,
    company_id: int,
    *,
    unread_only: bool = False,
    kinds: Sequence[str] | None = None,
    limit: int | None = None,
    offset: int = 0,
    archived: bool | None = None,
    only: ColumnElement[bool] | None = None,
    in_digest: bool | None = None,
) -> list[InboxMessage]:
    """Newest first; `offset` skips that many (paging, M2b); `kinds` keeps only those
    templates (M3b); `archived` keeps only archived (True) or unarchived (False) items, or
    both (None; M4c)."""
    stmt = select(InboxItemRow).where(InboxItemRow.company_id == company_id)
    if only is not None:  # a further condition (M29: the Needs you tab)
        stmt = stmt.where(only)
    if unread_only:
        stmt = stmt.where(InboxItemRow.read.is_(False))
    if kinds is not None:
        stmt = stmt.where(InboxItemRow.template.in_(kinds))
    if archived is not None:
        stmt = stmt.where(InboxItemRow.archived.is_(archived))
    if in_digest is not None:  # M27a (40.4): the default view hides the digest's items
        stmt = stmt.where(InboxItemRow.in_digest.is_(in_digest))
    stmt = stmt.order_by(InboxItemRow.id.desc()).offset(offset)
    if limit is not None:
        stmt = stmt.limit(limit)
    return _with_links(session, [_message(r) for r in session.scalars(stmt)])


def inbox_total(
    session: Session,
    company_id: int,
    *,
    unread_only: bool = False,
    kinds: Sequence[str] | None = None,
    archived: bool | None = None,
    only: ColumnElement[bool] | None = None,
    in_digest: bool | None = None,
) -> int:
    stmt = (
        select(func.count()).select_from(InboxItemRow).where(InboxItemRow.company_id == company_id)
    )
    if only is not None:
        stmt = stmt.where(only)
    if unread_only:
        stmt = stmt.where(InboxItemRow.read.is_(False))
    if kinds is not None:
        stmt = stmt.where(InboxItemRow.template.in_(kinds))
    if archived is not None:
        stmt = stmt.where(InboxItemRow.archived.is_(archived))
    if in_digest is not None:  # M27a (40.4): the default view hides the digest's items
        stmt = stmt.where(InboxItemRow.in_digest.is_(in_digest))
    return int(session.scalar(stmt) or 0)


def unread_count(session: Session, company_id: int) -> int:
    return int(
        session.scalar(
            select(func.count())
            .select_from(InboxItemRow)
            .where(InboxItemRow.company_id == company_id, InboxItemRow.read.is_(False))
        )
        or 0
    )


def mark_read(
    session: Session, company_id: int, item_id: int, *, read: bool = True
) -> InboxMessage:
    """Set an item's read flag (read=False marks it unread again)."""
    row = session.get(InboxItemRow, item_id)
    if row is None or row.company_id != company_id:
        raise UnknownInboxItemError(f"no inbox item {item_id}")
    row.read = read
    return _message(row)


def _own(session: Session, company_id: int, item_id: int) -> InboxItemRow:
    row = session.get(InboxItemRow, item_id)
    if row is None or row.company_id != company_id:
        raise UnknownInboxItemError(f"no inbox item {item_id}")
    return row


def mark_all_read(session: Session, company_id: int) -> int:
    """Mark every unread item read; returns how many changed (M4c)."""
    result = session.execute(
        update(InboxItemRow)
        .where(InboxItemRow.company_id == company_id, InboxItemRow.read.is_(False))
        .values(read=True)
    )
    return int(result.rowcount or 0)  # type: ignore[attr-defined]


def archive(
    session: Session, company_id: int, item_id: int, *, archived: bool = True
) -> InboxMessage:
    """Archive an item (it is read too) or bring it back (M4c)."""
    row = _own(session, company_id, item_id)
    row.archived = archived
    if archived:
        row.read = True
    return _message(row)


def archive_read(session: Session, company_id: int) -> int:
    """Archive every read item still in the inbox; returns how many (M4c)."""
    result = session.execute(
        update(InboxItemRow)
        .where(
            InboxItemRow.company_id == company_id,
            InboxItemRow.read.is_(True),
            InboxItemRow.archived.is_(False),
        )
        .values(archived=True)
    )
    return int(result.rowcount or 0)  # type: ignore[attr-defined]


def bookmark(
    session: Session, company_id: int, item_id: int, *, bookmarked: bool = True
) -> InboxMessage:
    """Star an item so it is never auto-archived (23.1, M10b); a bookmarked item that was
    archived comes back to the inbox."""
    row = _own(session, company_id, item_id)
    row.bookmarked = bookmarked
    if bookmarked:
        row.archived = False
    return _message(row)


def archive_events(session: Session, company_id: int, event_ids: Iterable[int]) -> int:
    """Archive the inbox items of answered events (23.1, M10b); returns how many changed."""
    ids = sorted(set(event_ids))
    if not ids:
        return 0
    result = session.execute(
        update(InboxItemRow)
        .where(
            InboxItemRow.company_id == company_id,
            InboxItemRow.link_kind == "event",
            InboxItemRow.link_id.in_(ids),
            InboxItemRow.archived.is_(False),
            InboxItemRow.bookmarked.is_(False),
        )
        .values(archived=True, read=True)
    )
    return int(result.rowcount or 0)  # type: ignore[attr-defined]


def auto_archive(
    session: Session,
    company_id: int,
    turn: int,
    months: int,
    keep: ColumnElement[bool] | None = None,
) -> int:
    """At month end, archive read, unbookmarked items `months` or more old (23.1, M10b), but
    none in `keep`: M76 (70.2), what still waits for the player stays until it is dealt with."""
    kept = false() if keep is None else func.coalesce(keep, false())  # a null link is no match
    result = session.execute(
        update(InboxItemRow)
        .where(
            InboxItemRow.company_id == company_id,
            InboxItemRow.read.is_(True),
            InboxItemRow.archived.is_(False),
            InboxItemRow.bookmarked.is_(False),
            InboxItemRow.turn <= turn - months,
            not_(kept),
        )
        .values(archived=True)
    )
    return int(result.rowcount or 0)  # type: ignore[attr-defined]


def _message(row: InboxItemRow) -> InboxMessage:
    return InboxMessage(
        id=row.id,
        turn=row.turn,
        template=row.template,
        title=row.title,
        body=row.body,
        link_kind=row.link_kind,
        link_id=row.link_id,
        read=row.read,
        archived=row.archived,
        bookmarked=row.bookmarked,
        in_digest=bool(row.in_digest),
    )


def get_item(session: Session, company_id: int, item_id: int) -> InboxMessage:
    """One inbox item, archived or not (M7c deep links)."""
    row = session.get(InboxItemRow, item_id)
    if row is None or row.company_id != company_id:
        raise UnknownInboxItemError(f"no inbox item {item_id}")
    return _with_links(session, [_message(row)])[0]


def event_item(session: Session, company_id: int, event_id: int) -> InboxMessage:
    """The inbox item that carries an event's card (M7c deep links)."""
    row = session.scalars(
        select(InboxItemRow)
        .where(
            InboxItemRow.company_id == company_id,
            InboxItemRow.link_kind == "event",
            InboxItemRow.link_id == event_id,
        )
        .order_by(InboxItemRow.id)
        .limit(1)
    ).first()
    if row is None:
        raise UnknownInboxItemError(f"no inbox item for event {event_id}")
    return _message(row)


def _with_links(session: Session, messages: list[InboxMessage]) -> list[InboxMessage]:
    """Attach each message's event links (M7c); saves before 0021 have none."""
    from dataclasses import replace

    from tst.db.models import InboxEventLinkRow
    from tst.db.state_io import has_table

    ids = [m.id for m in messages]
    if not ids or not has_table(session, InboxEventLinkRow):
        return messages
    links: dict[int, list[tuple[int, str]]] = {}
    for row in session.scalars(
        select(InboxEventLinkRow)
        .where(InboxEventLinkRow.item_id.in_(ids))
        .order_by(InboxEventLinkRow.item_id, InboxEventLinkRow.position)
    ):
        links.setdefault(row.item_id, []).append((row.event_id, row.label))
    return [replace(m, event_links=tuple(links.get(m.id, ()))) for m in messages]


# Templates asking the player to approve or decline something (24.1, 27.1, 31.4).
DECISION_TEMPLATES = frozenset(
    {"exec_proposal", "exec_pitch", "group_pitch", "group_review_proposal"}
)


def needs_you(state: GameState, balance: Balance | None = None) -> ColumnElement[bool]:
    """The Needs you tab (M29, 42.4): items of open major and critical events, and decision
    items from the month the oldest waiting proposal or pitch arrived on. M71 (P1): with
    `balance`, the item announcing each open offer (term sheets, a bridge, an approach, a
    raise request, a blocked deal) stays until it is answered or lapses. M76 (70.2): and so
    does the item for each area still without an owner, or still at a standstill."""
    cid = state.player.id
    open_ids = [
        e.id
        for e in state.open_events(cid)
        if e.status == "open" and e.severity in ("major", "critical")
    ]
    waiting = [p.turn for p in state.pending_proposals(cid)]
    waiting += [p.turn for p in state.pending_pitches(cid)]
    waiting += [p.turn for p in state.group_pitches if p.status == "pending"]
    clauses = [and_(InboxItemRow.link_kind == "event", InboxItemRow.link_id.in_(open_ids))]
    if waiting:
        clauses.append(
            and_(
                InboxItemRow.template.in_(DECISION_TEMPLATES),
                InboxItemRow.turn >= min(waiting),
            )
        )
    for person, turn in sorted({(v.person_id, v.since_turn) for v in state.succession.vacancies}):
        clauses.append(
            and_(
                InboxItemRow.template == "area_returned",
                InboxItemRow.turn == turn,
                InboxItemRow.link_id == person,
            )
        )
    if state.succession.stalls:
        clauses.append(
            and_(
                InboxItemRow.template == "area_stalled",
                InboxItemRow.turn.in_(sorted({x.since_turn for x in state.succession.stalls})),
            )
        )
    if balance is not None:
        from tst.sim.offers import open_offers

        for offer in open_offers(state, balance):
            match = [
                InboxItemRow.template == offer.template,
                InboxItemRow.turn >= offer.arrived_turn,
            ]
            if offer.link_id is not None:
                match.append(InboxItemRow.link_id == offer.link_id)
            clauses.append(and_(*match))
    return or_(*clauses)
