"""allow different users to submit the same public GitHub repository

Revision ID: 20260730_04
Revises: 20260730_03
Create Date: 2026-07-30
"""

from __future__ import annotations

from typing import Sequence

from alembic import op


revision: str = "20260730_04"
down_revision: str | None = "20260730_03"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_index(
        "ix_repositories_github_repository_id",
        table_name="repositories",
    )
    op.create_index(
        "ix_repositories_github_repository_id",
        "repositories",
        ["github_repository_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_repositories_github_repository_id",
        table_name="repositories",
    )
    op.create_index(
        "ix_repositories_github_repository_id",
        "repositories",
        ["github_repository_id"],
        unique=True,
    )
