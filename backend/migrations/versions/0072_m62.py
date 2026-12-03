"""M62: rivals with strategies (formulas.md 67). `strategy_record` holds every M62 record (rivals'
strategies after a founding or a switch, the relations ledger, the observed events behind it,
price wars and copies under way), one row each: `kind` names the collection and `data` the
record's fields (data-dictionary.md). Existing saves have none: every rival holds its 2010
strategy (rivals.yaml or its personality's default) and every relation is neutral.

Revision ID: 0072_m62
Revises: 0071_m57rb
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0072_m62"
down_revision: str | None = "0071_m57rb"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "strategy_record",
        sa.Column("n", sa.Integer(), primary_key=True),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
    )
    op.execute("UPDATE save_meta SET schema_version = 72")


def downgrade() -> None:
    op.drop_table("strategy_record")
    op.execute("UPDATE save_meta SET schema_version = 71")
