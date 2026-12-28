"""M78: honest scale (formulas.md 72). `scale_record` holds the player's MVNO agreements and the
runway warnings given to a parent beside a profitable unit, one row each: `kind` names the
collection and `data` the record's fields (data-dictionary.md). A bank gains `minority_bp`, the
share sold to outside holders, in its `finserv_record.data` (absent = 0: none sold). Existing saves
have no agreement and no warning.

Revision ID: 0078_m78
Revises: 0077_m76
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0078_m78"
down_revision: str | None = "0077_m76"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "scale_record",
        sa.Column("n", sa.Integer(), primary_key=True),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
    )
    op.execute("UPDATE save_meta SET schema_version = 78")


def downgrade() -> None:
    op.drop_table("scale_record")
    op.execute("UPDATE save_meta SET schema_version = 77")
