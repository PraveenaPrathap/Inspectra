"""add bounded source-file evidence to repository snapshots

Revision ID: 20260911_05
Revises: 20260730_04
Create Date: 2026-09-11
"""

from __future__ import annotations

from typing import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "20260911_05"
down_revision: str | None = "20260730_04"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "repository_snapshots",
        sa.Column(
            "source_files",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )
    op.alter_column("repository_snapshots", "source_files", server_default=None)


def downgrade() -> None:
    op.drop_column("repository_snapshots", "source_files")
