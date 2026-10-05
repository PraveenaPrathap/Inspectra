"""add advisory explanation comparisons

Revision ID: 20261005_07
Revises: 20261004_06
Create Date: 2026-10-05
"""

from __future__ import annotations

from typing import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261005_07"
down_revision: str | None = "20261004_06"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "explanation_comparisons",
        sa.Column("comparison_id", sa.Integer(), nullable=False),
        sa.Column("repository_id", sa.Integer(), nullable=False),
        sa.Column("snapshot_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("explanation_text", sa.Text(), nullable=False),
        sa.Column("results", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("limitations", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["repository_id"], ["repositories.repository_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["snapshot_id"], ["repository_snapshots.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("comparison_id"),
    )
    op.create_index("ix_explanation_comparisons_repository_id", "explanation_comparisons", ["repository_id"])
    op.create_index("ix_explanation_comparisons_snapshot_id", "explanation_comparisons", ["snapshot_id"])
    op.create_index("ix_explanation_comparisons_repository_snapshot", "explanation_comparisons", ["repository_id", "snapshot_id"])


def downgrade() -> None:
    op.drop_table("explanation_comparisons")
