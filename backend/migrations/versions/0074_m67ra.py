"""M67r-A (review 11 #28): `ix_candidate_closed`, a partial expression index on candidate
(COALESCE(resolved_turn, expires_turn), person_id) WHERE status != 'open', which June's
candidate prune (tst/db/history.py) reads a chunk at a time with no scan or temporary sort.
No data changes.

Revision ID: 0074_m67ra
Revises: 0073_m62
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0074_m67ra"
down_revision: str | None = "0073_m62"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_candidate_closed",
        "candidate",
        [sa.text("COALESCE(resolved_turn, expires_turn)"), "person_id"],
        sqlite_where=sa.text("status != 'open'"),
    )
    op.execute("UPDATE save_meta SET schema_version = 74")


def downgrade() -> None:
    op.drop_index("ix_candidate_closed", table_name="candidate")
    op.execute("UPDATE save_meta SET schema_version = 73")
