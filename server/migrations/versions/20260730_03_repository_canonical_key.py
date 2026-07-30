"""add repository canonical key uniqueness for new records

Revision ID: 20260730_03
Revises: 20260730_02
Create Date: 2026-07-30
"""

from __future__ import annotations

from typing import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "20260730_03"
down_revision: str | None = "20260730_02"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "repositories",
        sa.Column("canonical_key", sa.String(length=300), nullable=True),
    )
    op.create_index(
        "uq_repositories_active_owner_canonical_key",
        "repositories",
        ["user_id", "canonical_key"],
        unique=True,
        postgresql_where=sa.text(
            "deleted_at IS NULL AND canonical_key IS NOT NULL"
        ),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_repositories_active_owner_canonical_key",
        table_name="repositories",
    )
    op.drop_column("repositories", "canonical_key")
