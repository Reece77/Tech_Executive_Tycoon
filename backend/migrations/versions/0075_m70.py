"""M70: the talent pipeline (formulas.md 69). `talent_record` holds every M70 record (scouts'
assignments, the talent pool, scouts' reports, partnerships and goodwill, interns, graduate
places, own graduates, employer reputation, courses, training budgets and rivals' shortlists),
one row each: `kind` names the collection and `data` the record's fields (data-dictionary.md).
Existing saves have none: no scout, partnership or course, and an empty pool.

Revision ID: 0075_m70
Revises: 0074_m67ra
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0075_m70"
down_revision: str | None = "0074_m67ra"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "talent_record",
        sa.Column("n", sa.Integer(), primary_key=True),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
    )
    op.execute("UPDATE save_meta SET schema_version = 75")


def downgrade() -> None:
    op.drop_table("talent_record")
    op.execute("UPDATE save_meta SET schema_version = 74")
