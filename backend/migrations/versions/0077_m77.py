"""M77: the board's year (formulas.md 71). `board_record` holds the yearly expectations, the
board's requests and the CEO's asks, one row each: `kind` names the collection and `data` the
record's fields (data-dictionary.md). Contract clauses need no table: they are `clauses` rows
of `career_record`. Existing saves have none: the board sets its expectations in the first
month played after loading.

Revision ID: 0077_m77
Revises: 0076_m72
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0077_m77"
down_revision: str | None = "0076_m72"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "board_record",
        sa.Column("n", sa.Integer(), primary_key=True),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
    )
    op.execute("UPDATE save_meta SET schema_version = 77")


def downgrade() -> None:
    op.drop_table("board_record")
    op.execute("DELETE FROM career_record WHERE kind = 'clauses'")
    op.execute("UPDATE save_meta SET schema_version = 76")
