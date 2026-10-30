"""store evidence-bound report contents

Revision ID: 20261005_09
Revises: 20261005_08
Create Date: 2026-10-05
"""

from __future__ import annotations

from typing import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "20261005_09"
down_revision: str | None = "20261005_08"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("reports", sa.Column("snapshot_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("reports", sa.Column("analysis_id", sa.Integer(), nullable=True))
    op.add_column("reports", sa.Column("explanation_comparison_id", sa.Integer(), nullable=True))
    op.add_column("reports", sa.Column("content", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.execute("UPDATE reports SET content = '{}'::jsonb WHERE content IS NULL")
    op.alter_column("reports", "content", nullable=False)
    op.create_index("ix_reports_snapshot_id", "reports", ["snapshot_id"])
    op.create_index("ix_reports_analysis_id", "reports", ["analysis_id"])
    op.create_index("ix_reports_explanation_comparison_id", "reports", ["explanation_comparison_id"])
    op.create_foreign_key("fk_reports_snapshot_id", "reports", "repository_snapshots", ["snapshot_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_reports_analysis_id", "reports", "analysis_results", ["analysis_id"], ["analysis_id"], ondelete="SET NULL")
    op.create_foreign_key("fk_reports_explanation_comparison_id", "reports", "explanation_comparisons", ["explanation_comparison_id"], ["comparison_id"], ondelete="SET NULL")


def downgrade() -> None:
    op.drop_constraint("fk_reports_explanation_comparison_id", "reports", type_="foreignkey")
    op.drop_constraint("fk_reports_analysis_id", "reports", type_="foreignkey")
    op.drop_constraint("fk_reports_snapshot_id", "reports", type_="foreignkey")
    op.drop_index("ix_reports_explanation_comparison_id", table_name="reports")
    op.drop_index("ix_reports_analysis_id", table_name="reports")
    op.drop_index("ix_reports_snapshot_id", table_name="reports")
    op.drop_column("reports", "content")
    op.drop_column("reports", "explanation_comparison_id")
    op.drop_column("reports", "analysis_id")
    op.drop_column("reports", "snapshot_id")
