"""add recruitment opportunities applications and notifications

Revision ID: 20261205_13
Revises: 20261205_12
Create Date: 2026-12-05
"""
from __future__ import annotations
from typing import Sequence
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from alembic import op

revision: str = "20261205_13"
down_revision: str | None = "20261205_12"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

def upgrade() -> None:
    op.create_table("recruitment_jobs", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("hr_user_id", sa.Integer(), sa.ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False), sa.Column("title", sa.String(160), nullable=False), sa.Column("company_name", sa.String(160), nullable=False), sa.Column("location", sa.String(160)), sa.Column("description", sa.Text(), nullable=False), sa.Column("status", sa.String(20), nullable=False, server_default="open"), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False), sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False), sa.CheckConstraint("status IN ('open', 'closed')", name="ck_recruitment_jobs_status"))
    op.create_index("ix_recruitment_jobs_hr_user_id", "recruitment_jobs", ["hr_user_id"])
    op.create_table("job_applications", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("job_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("recruitment_jobs.id", ondelete="CASCADE"), nullable=False), sa.Column("applicant_user_id", sa.Integer(), sa.ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False), sa.Column("cv_url", sa.Text(), nullable=False), sa.Column("portfolio_url", sa.Text()), sa.Column("cover_note", sa.Text()), sa.Column("status", sa.String(30), nullable=False, server_default="submitted"), sa.Column("reviewer_note", sa.Text()), sa.Column("reviewed_at", sa.DateTime(timezone=True)), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False), sa.UniqueConstraint("job_id", "applicant_user_id", name="uq_job_applications_job_applicant"), sa.CheckConstraint("status IN ('submitted', 'under_review', 'interview_invited', 'rejected')", name="ck_job_applications_status"))
    op.create_index("ix_job_applications_job_id", "job_applications", ["job_id"]); op.create_index("ix_job_applications_applicant_user_id", "job_applications", ["applicant_user_id"])
    op.create_table("application_repositories", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("application_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("job_applications.id", ondelete="CASCADE"), nullable=False), sa.Column("repository_id", sa.Integer(), sa.ForeignKey("repositories.repository_id", ondelete="RESTRICT"), nullable=False), sa.UniqueConstraint("application_id", "repository_id", name="uq_application_repositories_application_repository"))
    op.create_index("ix_application_repositories_application_id", "application_repositories", ["application_id"]); op.create_index("ix_application_repositories_repository_id", "application_repositories", ["repository_id"])
    op.create_table("notifications", sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True), sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False), sa.Column("notification_type", sa.String(60), nullable=False), sa.Column("title", sa.String(200), nullable=False), sa.Column("message", sa.Text(), nullable=False), sa.Column("link", sa.String(300)), sa.Column("read_at", sa.DateTime(timezone=True)), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False))
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"])

def downgrade() -> None:
    op.drop_table("notifications"); op.drop_table("application_repositories"); op.drop_table("job_applications"); op.drop_table("recruitment_jobs")
