"""nullable detector scores

A pair is created by the first detector that finds it; the other scores stay NULL
until their stage has run, rather than holding a misleading 0.

Revision ID: 0003
Revises: 0002
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLUMNS = ("ast_score", "embed_score", "final_score")


def upgrade() -> None:
    for column in COLUMNS:
        op.alter_column("pair_results", column, existing_type=sa.Double(), nullable=True)


def downgrade() -> None:
    # Incomplete results cannot satisfy NOT NULL; re-running the pipeline rebuilds them.
    op.execute("DELETE FROM pair_results WHERE " + " OR ".join(f"{c} IS NULL" for c in COLUMNS))
    for column in COLUMNS:
        op.alter_column("pair_results", column, existing_type=sa.Double(), nullable=False)
