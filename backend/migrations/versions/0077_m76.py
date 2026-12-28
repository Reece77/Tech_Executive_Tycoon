"""M76: succession (formulas.md 70). `succession_record` holds every succession record (deputies,
areas left without an owner, areas that do nothing, staff by month, notices given once), one row
each: `kind` names the collection and `data` the record's fields (data-dictionary.md). Existing
saves start with none: an area that lost its owner before this version is not known.

Revision ID: 0077_m76
Revises: 0076_m72
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0077_m76"
down_revision: str | None = "0076_m72"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "succession_record",
        sa.Column("n", sa.Integer(), primary_key=True),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
    )
    op.execute("UPDATE save_meta SET schema_version = 77")


def downgrade() -> None:
    op.drop_table("succession_record")
    op.execute("UPDATE save_meta SET schema_version = 76")
