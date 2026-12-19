"""Explain for M70's numbers (docs/formulas.md 69.7, 69.9): the company's training spend. Public
figures only: the fees posted to the books, the budgets the player set and the courses running.
Never a course's gain, a person's true skills or potential."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import func, select

from tst.advisor.model import Explanation, Item, MetricDef, Point
from tst.db.models import LedgerEntryRow, LedgerLineRow
from tst.sim.ledger import GENERAL_ADMIN

if TYPE_CHECKING:
    from tst.advisor.build import Builder

MEMO = "Training: "  # tst.sim.talent.training.book's memo


def training_spend(b: Builder, m: MetricDef, entity: str | None) -> Explanation:
    """Course fees posted over the last twelve months, by month, with the budgets the player
    set for this year and what their owners have spent of them."""
    rows = b.session.execute(
        select(LedgerEntryRow.turn, func.sum(LedgerLineRow.amount_cents))
        .join(LedgerLineRow.entry)
        .where(
            LedgerEntryRow.company_id == b.company,
            LedgerEntryRow.memo.startswith(MEMO),
            LedgerLineRow.account_code == GENERAL_ADMIN,
            LedgerEntryRow.turn >= b.since,
            LedgerEntryRow.turn <= b.played,
        )
        .group_by(LedgerEntryRow.turn)
    ).all()
    by_turn = {int(t): float(c) for t, c in rows}
    trend = tuple(Point(t, by_turn.get(t, 0.0)) for t in range(b.since, b.played + 1))
    total = sum(by_turn.values())
    t = b.state.talent
    budgets = [x for x in t.budgets if x.company_id == b.company]
    running = [c for c in t.courses if c.company_id == b.company]
    items = [
        Item("Course fees, last 12 months", total, "cents"),
        Item("Training budgets set for the year", sum(x.cents_year for x in budgets), "cents"),
        Item("Spent from them by their owners", sum(x.spent_cents for x in budgets), "cents"),
        Item("Courses running now", len(running), "count"),
    ]
    if total > 0 or running:
        note = (
            "Course fees by month. A course raises skills toward potential faster than work "
            "does, and takes a share of the person's time while it runs; a training centre "
            "lowers the fee."
        )
    else:
        note = "No courses yet: book one on the Training screen, or set a department's budget."
    return b._out(m, entity, total, items, note, trend, [])
