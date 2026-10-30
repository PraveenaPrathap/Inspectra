"""add submitted-report review workflow

Revision ID: 20261030_10
Revises: 20261005_09
Create Date: 2026-10-30
"""

from __future__ import annotations

from typing import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "20261030_10"
down_revision: str | None = "20261005_09"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("reports", sa.Column("status", sa.String(length=30), server_default="draft", nullable=False))
    op.add_column("reports", sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("reports", sa.Column("reviewed_by_user_id", sa.Integer(), nullable=True))
    op.add_column("reports", sa.Column("review_comment", sa.Text(), nullable=True))
    op.add_column("reports", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_reports_reviewed_by_user_id", "reports", ["reviewed_by_user_id"])
    op.create_foreign_key("fk_reports_reviewed_by_user_id", "reports", "users", ["reviewed_by_user_id"], ["user_id"], ondelete="SET NULL")
    op.create_check_constraint("ck_reports_status", "reports", "status IN ('draft', 'submitted', 'approved', 'rejected', 'changes_requested')")


def downgrade() -> None:
    op.drop_constraint("ck_reports_status", "reports", type_="check")
    op.drop_constraint("fk_reports_reviewed_by_user_id", "reports", type_="foreignkey")
    op.drop_index("ix_reports_reviewed_by_user_id", table_name="reports")
    op.drop_column("reports", "reviewed_at")
    op.drop_column("reports", "review_comment")
    op.drop_column("reports", "reviewed_by_user_id")
    op.drop_column("reports", "submitted_at")
    op.drop_column("reports", "status")
