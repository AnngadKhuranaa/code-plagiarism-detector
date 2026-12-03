"""candidate stats and embedding batch id

Batches record how many of the possible pairs were scored, and embeddings carry
their batch so nearest-neighbour search can filter on the indexed table.

Revision ID: 0005
Revises: 0004
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STATS = ("pairs_possible", "pairs_checked", "pairs_from_fingerprints", "pairs_from_neighbours")


def upgrade() -> None:
    for column in STATS:
        op.add_column("batches", sa.Column(column, sa.Integer(), nullable=True))
    op.add_column("submission_embeddings", sa.Column("batch_id", sa.Integer(), nullable=True))
    op.execute(
        "UPDATE submission_embeddings AS e SET batch_id = s.batch_id "
        "FROM submissions AS s WHERE s.id = e.submission_id"
    )
    op.alter_column("submission_embeddings", "batch_id", nullable=False)
    op.create_foreign_key(
        op.f("fk_submission_embeddings_batch_id"),
        "submission_embeddings",
        "batches",
        ["batch_id"],
        ["id"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("fk_submission_embeddings_batch_id"), "submission_embeddings", type_="foreignkey"
    )
    op.drop_column("submission_embeddings", "batch_id")
    for column in STATS:
        op.drop_column("batches", column)
