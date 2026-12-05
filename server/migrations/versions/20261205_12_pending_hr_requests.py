"""allow pending HR access requests

Revision ID: 20261205_12
Revises: 20261108_11
Create Date: 2026-12-05
"""

from __future__ import annotations

from typing import Sequence

from alembic import op


revision: str = "20261205_12"
down_revision: str | None = "20261108_11"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("ck_users_status", "users", type_="check")
    op.create_check_constraint("ck_users_status", "users", "status IN ('pending', 'active', 'inactive')")


def downgrade() -> None:
    op.execute("UPDATE users SET status = 'inactive' WHERE status = 'pending'")
    op.drop_constraint("ck_users_status", "users", type_="check")
    op.create_check_constraint("ck_users_status", "users", "status IN ('active', 'inactive')")
