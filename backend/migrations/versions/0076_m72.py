"""M72: "never" is null, not -1 (review 12, R12-15 and R12-37). A medical design's
`redesign_until` and a drug's `blocked_until` stored -1 for "never"; a month before 2010 is a
negative turn (ADR-0024), so -1 read as a redesign or a recall in progress. Existing records with
-1 become null (JSON `null` in `medical_record.data` and `pharma_record.data`).

Revision ID: 0076_m72
Revises: 0075_m70
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0076_m72"
down_revision: str | None = "0075_m70"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_FIELDS = (
    ("medical_record", "med_designs", "redesign_until"),
    ("pharma_record", "pharma_drugs", "blocked_until"),
)


def upgrade() -> None:
    for table, kind, field in _FIELDS:
        op.execute(
            f"UPDATE {table} SET data = json_set(data, '$.{field}', json('null')) "
            f"WHERE kind = '{kind}' AND json_extract(data, '$.{field}') = -1"
        )
    op.execute("UPDATE save_meta SET schema_version = 76")


def downgrade() -> None:
    for table, kind, field in _FIELDS:
        op.execute(
            f"UPDATE {table} SET data = json_set(data, '$.{field}', -1) "
            f"WHERE kind = '{kind}' AND json_type(data, '$.{field}') = 'null'"
        )
    op.execute("UPDATE save_meta SET schema_version = 75")
