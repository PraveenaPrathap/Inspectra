"""cascade explanation comparisons when a snapshot is removed

Revision ID: 20261005_08
Revises: 20261005_07
Create Date: 2026-10-05
"""

from __future__ import annotations

from typing import Sequence

from alembic import op


revision: str = "20261005_08"
down_revision: str | None = "20261005_07"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint(
        "explanation_comparisons_snapshot_id_fkey",
        "explanation_comparisons",
        type_="foreignkey",
    )
    op.create_foreign_key(
        "explanation_comparisons_snapshot_id_fkey",
        "explanation_comparisons",
        "repository_snapshots",
        ["snapshot_id"],
        ["id"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    op.drop_constraint(
        "explanation_comparisons_snapshot_id_fkey",
        "explanation_comparisons",
        type_="foreignkey",
    )
    op.create_foreign_key(
        "explanation_comparisons_snapshot_id_fkey",
        "explanation_comparisons",
        "repository_snapshots",
        ["snapshot_id"],
        ["id"],
        ondelete="RESTRICT",
    )
