"""add identity repository job and audit foundation

Revision ID: 20260730_01
Revises:
Create Date: 2026-07-30
"""

from __future__ import annotations

import uuid
from typing import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "20260730_01"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _backfill_uuid(table_name: str, integer_key: str, uuid_column: str) -> None:
    connection = op.get_bind()
    rows = connection.execute(
        sa.text(f"SELECT {integer_key} FROM {table_name}")
    ).scalars()
    for row_id in rows:
        connection.execute(
            sa.text(
                f"UPDATE {table_name} "
                f"SET {uuid_column} = :public_id "
                f"WHERE {integer_key} = :row_id"
            ),
            {"public_id": uuid.uuid4(), "row_id": row_id},
        )


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("public_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("status", sa.String(length=20), server_default="active", nullable=False),
    )
    op.add_column("users", sa.Column("github_username", sa.String(length=100), nullable=True))
    op.add_column(
        "users",
        sa.Column(
            "github_identity_status",
            sa.String(length=40),
            server_default="not_provided",
            nullable=False,
        ),
    )
    op.add_column("users", sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "users",
        sa.Column(
            "password_changed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.add_column("users", sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "users",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    _backfill_uuid("users", "user_id", "public_id")
    op.alter_column("users", "public_id", nullable=False)
    op.execute("UPDATE users SET role = 'administrator' WHERE role = 'admin'")
    op.create_index("ix_users_public_id", "users", ["public_id"], unique=True)
    op.create_check_constraint(
        "ck_users_role",
        "users",
        "role IN ('developer', 'reviewer', 'administrator')",
    )
    op.create_check_constraint(
        "ck_users_status",
        "users",
        "status IN ('active', 'inactive')",
    )
    op.create_check_constraint(
        "ck_users_github_identity_status",
        "users",
        "github_identity_status IN ('not_provided', 'self_declared_unverified')",
    )

    op.add_column(
        "repositories",
        sa.Column("public_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "repositories",
        sa.Column("github_repository_id", sa.BigInteger(), nullable=True),
    )
    op.add_column(
        "repositories",
        sa.Column("visibility", sa.String(length=20), server_default="public", nullable=False),
    )
    op.add_column(
        "repositories",
        sa.Column("default_branch", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "repositories",
        sa.Column("status", sa.String(length=40), server_default="submitted", nullable=False),
    )
    op.add_column(
        "repositories",
        sa.Column("last_synchronized_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "repositories",
        sa.Column("last_error_code", sa.String(length=100), nullable=True),
    )
    op.add_column("repositories", sa.Column("last_error_message", sa.Text(), nullable=True))
    op.add_column(
        "repositories",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.add_column("repositories", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))
    _backfill_uuid("repositories", "repository_id", "public_id")
    op.alter_column("repositories", "public_id", nullable=False)
    op.execute(
        "UPDATE repositories SET status = 'ready' "
        "WHERE repository_id IN (SELECT repository_id FROM github_data)"
    )
    op.execute(
        "UPDATE repositories SET status = 'completed' "
        "WHERE repository_id IN (SELECT repository_id FROM analysis_results)"
    )
    op.create_index("ix_repositories_public_id", "repositories", ["public_id"], unique=True)
    op.create_index(
        "ix_repositories_github_repository_id",
        "repositories",
        ["github_repository_id"],
        unique=True,
    )
    op.create_check_constraint(
        "ck_repositories_visibility",
        "repositories",
        "visibility IN ('public', 'private')",
    )
    op.create_check_constraint(
        "ck_repositories_status",
        "repositories",
        "status IN ('submitted', 'collecting', 'ready', 'collection_failed', "
        "'analyzing', 'completed', 'analysis_failed')",
    )

    op.create_table(
        "user_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("refresh_token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoke_reason", sa.String(length=100), nullable=True),
        sa.Column("ip_address", sa.String(length=45), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("refresh_token_hash"),
    )
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])
    op.create_index("ix_user_sessions_expires_at", "user_sessions", ["expires_at"])

    op.create_table(
        "verification_tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("purpose", sa.String(length=30), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "purpose IN ('verify_email', 'reset_password')",
            name="ck_verification_tokens_purpose",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index("ix_verification_tokens_user_id", "verification_tokens", ["user_id"])
    op.create_index("ix_verification_tokens_expires_at", "verification_tokens", ["expires_at"])

    op.create_table(
        "repository_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("repository_id", sa.Integer(), nullable=False),
        sa.Column("github_repository_id", sa.BigInteger(), nullable=False),
        sa.Column("commit_sha", sa.String(length=40), nullable=False),
        sa.Column("default_branch", sa.String(length=255), nullable=False),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("languages", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("branches", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("commits", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("contributors", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("pull_requests", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("reviews", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("workflows", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("file_tree", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("readme_text", sa.Text(), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("collector_version", sa.String(length=50), nullable=False),
        sa.Column("coverage", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["repository_id"],
            ["repositories.repository_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "repository_id",
            "commit_sha",
            name="uq_repository_snapshots_repository_commit",
        ),
    )
    op.create_index(
        "ix_repository_snapshots_repository_id",
        "repository_snapshots",
        ["repository_id"],
    )
    op.add_column(
        "repositories",
        sa.Column("latest_snapshot_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_repositories_latest_snapshot_id",
        "repositories",
        "repository_snapshots",
        ["latest_snapshot_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_table(
        "jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("job_type", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="queued", nullable=False),
        sa.Column("requested_by_user_id", sa.Integer(), nullable=True),
        sa.Column("repository_id", sa.Integer(), nullable=True),
        sa.Column("analysis_id", sa.Integer(), nullable=True),
        sa.Column("report_id", sa.Integer(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=100), nullable=False),
        sa.Column("progress_percent", sa.Integer(), server_default="0", nullable=False),
        sa.Column("stage", sa.String(length=100), nullable=True),
        sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("max_attempts", sa.Integer(), server_default="3", nullable=False),
        sa.Column("worker_task_id", sa.String(length=255), nullable=True),
        sa.Column("error_code", sa.String(length=100), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("queued_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancel_requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "job_type IN ('repository_sync', 'repository_analysis', "
            "'repository_insights', 'explanation_comparison', 'report_pdf')",
            name="ck_jobs_job_type",
        ),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'failed', 'cancelled')",
            name="ck_jobs_status",
        ),
        sa.CheckConstraint(
            "progress_percent >= 0 AND progress_percent <= 100",
            name="ck_jobs_progress_percent",
        ),
        sa.ForeignKeyConstraint(
            ["analysis_id"],
            ["analysis_results.analysis_id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["reports.report_id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["repository_id"],
            ["repositories.repository_id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["requested_by_user_id"],
            ["users.user_id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_jobs_requested_by_user_id", "jobs", ["requested_by_user_id"])
    op.create_index("ix_jobs_repository_id", "jobs", ["repository_id"])
    op.create_index("ix_jobs_analysis_id", "jobs", ["analysis_id"])
    op.create_index("ix_jobs_report_id", "jobs", ["report_id"])
    op.create_index("ix_jobs_status_created_at", "jobs", ["status", "created_at"])
    op.create_index(
        "uq_jobs_active_repository_type",
        "jobs",
        ["repository_id", "job_type"],
        unique=True,
        postgresql_where=sa.text("status IN ('queued', 'running')"),
    )

    op.create_table(
        "audit_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("resource_type", sa.String(length=50), nullable=False),
        sa.Column("resource_id", sa.String(length=100), nullable=True),
        sa.Column("outcome", sa.String(length=30), nullable=False),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("request_id", sa.String(length=100), nullable=True),
        sa.Column("ip_address", sa.String(length=45), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.user_id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_events_actor_user_id", "audit_events", ["actor_user_id"])
    op.create_index("ix_audit_events_action", "audit_events", ["action"])
    op.create_index("ix_audit_events_request_id", "audit_events", ["request_id"])
    op.create_index("ix_audit_events_created_at", "audit_events", ["created_at"])


def downgrade() -> None:
    op.drop_table("audit_events")
    op.drop_table("jobs")
    op.drop_constraint(
        "fk_repositories_latest_snapshot_id",
        "repositories",
        type_="foreignkey",
    )
    op.drop_column("repositories", "latest_snapshot_id")
    op.drop_table("repository_snapshots")
    op.drop_table("verification_tokens")
    op.drop_table("user_sessions")

    op.drop_constraint("ck_repositories_status", "repositories", type_="check")
    op.drop_constraint("ck_repositories_visibility", "repositories", type_="check")
    op.drop_index("ix_repositories_github_repository_id", table_name="repositories")
    op.drop_index("ix_repositories_public_id", table_name="repositories")
    for column in (
        "deleted_at",
        "updated_at",
        "last_error_message",
        "last_error_code",
        "last_synchronized_at",
        "status",
        "default_branch",
        "visibility",
        "github_repository_id",
        "public_id",
    ):
        op.drop_column("repositories", column)

    op.drop_constraint("ck_users_github_identity_status", "users", type_="check")
    op.drop_constraint("ck_users_status", "users", type_="check")
    op.drop_constraint("ck_users_role", "users", type_="check")
    op.drop_index("ix_users_public_id", table_name="users")
    op.execute("UPDATE users SET role = 'admin' WHERE role = 'administrator'")
    for column in (
        "updated_at",
        "last_login_at",
        "password_changed_at",
        "email_verified_at",
        "github_identity_status",
        "github_username",
        "status",
        "public_id",
    ):
        op.drop_column("users", column)
