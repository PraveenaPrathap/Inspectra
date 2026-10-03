"""bind analyses to immutable repository snapshots

Revision ID: 20261004_06
Revises: 20260911_05
Create Date: 2026-10-04
"""

from __future__ import annotations

from typing import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261004_06"
down_revision: str | None = "20260911_05"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("analysis_results", sa.Column("snapshot_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key("fk_analysis_results_snapshot_id", "analysis_results", "repository_snapshots", ["snapshot_id"], ["id"], ondelete="RESTRICT")
    op.create_index("ix_analysis_results_snapshot_id", "analysis_results", ["snapshot_id"])
    op.create_unique_constraint("uq_analysis_results_repository_snapshot", "analysis_results", ["repository_id", "snapshot_id"])


def downgrade() -> None:
    op.drop_constraint("uq_analysis_results_repository_snapshot", "analysis_results", type_="unique")
    op.drop_index("ix_analysis_results_snapshot_id", table_name="analysis_results")
    op.drop_constraint("fk_analysis_results_snapshot_id", "analysis_results", type_="foreignkey")
    op.drop_column("analysis_results", "snapshot_id")
