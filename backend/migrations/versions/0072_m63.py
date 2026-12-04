"""M63: people depth (formulas.md 68). `career_record` holds every people-depth record (career
records with ambitions, morale reasons, mentor pairs, approach notes), one row each: `kind` names
the collection, `key` its id and `data` the record's fields (data-dictionary.md). Existing saves
have none: their people's ambitions are drawn in the first month after loading, from their own
stream key (`careers`, (0, person id) at turn 0), so no other draw moves.

Revision ID: 0072_m63
Revises: 0071_m57rb
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0072_m63"
down_revision: str | None = "0071_m57rb"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "career_record",
        sa.Column("kind", sa.String(), primary_key=True),
        sa.Column("key", sa.Integer(), primary_key=True),
        sa.Column("data", sa.JSON(), nullable=False),
    )
    op.execute("UPDATE save_meta SET schema_version = 72")


def downgrade() -> None:
    op.drop_table("career_record")
    op.execute("UPDATE save_meta SET schema_version = 71")
