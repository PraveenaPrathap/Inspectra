"""assign submitted reports to a specific reviewer

Revision ID: 20261108_11
Revises: 20261030_10
Create Date: 2026-11-08
"""

from __future__ import annotations

from typing import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "20261108_11"
down_revision: str | None = "20261030_10"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("reports", sa.Column("assigned_reviewer_user_id", sa.Integer(), nullable=True))
    op.create_index("ix_reports_assigned_reviewer_user_id", "reports", ["assigned_reviewer_user_id"])
    op.create_foreign_key("fk_reports_assigned_reviewer_user_id", "reports", "users", ["assigned_reviewer_user_id"], ["user_id"], ondelete="SET NULL")


def downgrade() -> None:
    op.drop_constraint("fk_reports_assigned_reviewer_user_id", "reports", type_="foreignkey")
    op.drop_index("ix_reports_assigned_reviewer_user_id", table_name="reports")
    op.drop_column("reports", "assigned_reviewer_user_id")
