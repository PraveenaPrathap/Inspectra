import uuid

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    DECIMAL,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class User(Base):
    __tablename__ = "users"

    user_id = Column(Integer, primary_key=True, index=True)
    public_id = Column(UUID(as_uuid=True), default=uuid.uuid4, unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(150), unique=True, nullable=False, index=True)
    password_hash = Column(Text, nullable=False)
    role = Column(String(50), nullable=False, default="developer")
    status = Column(String(20), nullable=False, default="active", server_default=text("'active'"))
    github_username = Column(String(100), nullable=True)
    github_identity_status = Column(
        String(40),
        nullable=False,
        default="not_provided",
        server_default=text("'not_provided'"),
    )
    email_verified_at = Column(DateTime(timezone=True), nullable=True)
    password_changed_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_login_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    repositories = relationship("Repository", back_populates="owner", cascade="all, delete")
    sessions = relationship("UserSession", back_populates="user", cascade="all, delete")
    verification_tokens = relationship("VerificationToken", back_populates="user", cascade="all, delete")

    __table_args__ = (
        Index("uq_users_email_lower", func.lower(email), unique=True),
        CheckConstraint(
            "role IN ('developer', 'reviewer', 'administrator')",
            name="ck_users_role",
        ),
        CheckConstraint(
            "status IN ('pending', 'active', 'inactive')",
            name="ck_users_status",
        ),
        CheckConstraint(
            "github_identity_status IN ('not_provided', 'self_declared_unverified')",
            name="ck_users_github_identity_status",
        ),
    )


class Repository(Base):
    __tablename__ = "repositories"

    repository_id = Column(Integer, primary_key=True, index=True)
    public_id = Column(UUID(as_uuid=True), default=uuid.uuid4, unique=True, nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    github_repository_id = Column(BigInteger, nullable=True, index=True)
    canonical_key = Column(String(300), nullable=True)
    repository_url = Column(Text, nullable=False)
    repository_name = Column(String(150), nullable=True)
    owner_name = Column(String(100), nullable=True)
    language = Column(String(100), nullable=True)
    visibility = Column(String(20), nullable=False, default="public", server_default=text("'public'"))
    default_branch = Column(String(255), nullable=True)
    status = Column(String(40), nullable=False, default="submitted", server_default=text("'submitted'"))
    latest_snapshot_id = Column(
        UUID(as_uuid=True),
        ForeignKey(
            "repository_snapshots.id",
            name="fk_repositories_latest_snapshot_id",
            ondelete="SET NULL",
            use_alter=True,
        ),
        nullable=True,
    )
    last_synchronized_at = Column(DateTime(timezone=True), nullable=True)
    last_error_code = Column(String(100), nullable=True)
    last_error_message = Column(Text, nullable=True)
    submitted_date = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)

    owner = relationship("User", back_populates="repositories")
    github_data = relationship("GitHubData", back_populates="repository", cascade="all, delete", uselist=False)
    analysis_results = relationship("AnalysisResult", back_populates="repository", cascade="all, delete")
    explanation_comparisons = relationship(
        "ExplanationComparison", back_populates="repository", cascade="all, delete"
    )
    reports = relationship("Report", back_populates="repository", cascade="all, delete")
    snapshots = relationship(
        "RepositorySnapshot",
        back_populates="repository",
        cascade="all, delete",
        foreign_keys="RepositorySnapshot.repository_id",
    )
    latest_snapshot = relationship(
        "RepositorySnapshot",
        foreign_keys=[latest_snapshot_id],
        post_update=True,
    )

    __table_args__ = (
        CheckConstraint(
            "visibility IN ('public', 'private')",
            name="ck_repositories_visibility",
        ),
        CheckConstraint(
            "status IN ('submitted', 'collecting', 'ready', 'collection_failed', "
            "'analyzing', 'completed', 'analysis_failed')",
            name="ck_repositories_status",
        ),
        Index(
            "uq_repositories_active_owner_canonical_key",
            "user_id",
            "canonical_key",
            unique=True,
            postgresql_where=text(
                "deleted_at IS NULL AND canonical_key IS NOT NULL"
            ),
        ),
    )


class UserSession(Base):
    __tablename__ = "user_sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    refresh_token_hash = Column(String(64), unique=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    last_used_at = Column(DateTime(timezone=True), nullable=True)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    revoke_reason = Column(String(100), nullable=True)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    user = relationship("User", back_populates="sessions")


class VerificationToken(Base):
    __tablename__ = "verification_tokens"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    purpose = Column(String(30), nullable=False)
    token_hash = Column(String(64), unique=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    used_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    user = relationship("User", back_populates="verification_tokens")

    __table_args__ = (
        CheckConstraint(
            "purpose IN ('verify_email', 'reset_password')",
            name="ck_verification_tokens_purpose",
        ),
    )


class RepositorySnapshot(Base):
    __tablename__ = "repository_snapshots"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    repository_id = Column(
        Integer,
        ForeignKey("repositories.repository_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    github_repository_id = Column(BigInteger, nullable=False)
    commit_sha = Column(String(40), nullable=False)
    default_branch = Column(String(255), nullable=False)
    github_metadata = Column("metadata", JSONB, nullable=False, default=dict)
    languages = Column(JSONB, nullable=False, default=dict)
    branches = Column(JSONB, nullable=False, default=list)
    commits = Column(JSONB, nullable=False, default=list)
    contributors = Column(JSONB, nullable=False, default=list)
    pull_requests = Column(JSONB, nullable=False, default=list)
    reviews = Column(JSONB, nullable=False, default=list)
    workflows = Column(JSONB, nullable=False, default=list)
    file_tree = Column(JSONB, nullable=False, default=dict)
    source_files = Column(JSONB, nullable=False, default=list)
    readme_text = Column(Text, nullable=True)
    collected_at = Column(DateTime(timezone=True), nullable=False)
    collector_version = Column(String(50), nullable=False)
    coverage = Column(JSONB, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    repository = relationship(
        "Repository",
        back_populates="snapshots",
        foreign_keys=[repository_id],
    )
    explanation_comparisons = relationship(
        "ExplanationComparison", back_populates="snapshot", cascade="all, delete"
    )

    __table_args__ = (
        UniqueConstraint(
            "repository_id",
            "commit_sha",
            name="uq_repository_snapshots_repository_commit",
        ),
    )


class Job(Base):
    __tablename__ = "jobs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_type = Column(String(40), nullable=False)
    status = Column(String(20), nullable=False, default="queued", server_default=text("'queued'"))
    requested_by_user_id = Column(
        Integer,
        ForeignKey("users.user_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    repository_id = Column(
        Integer,
        ForeignKey("repositories.repository_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    analysis_id = Column(
        Integer,
        ForeignKey("analysis_results.analysis_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    report_id = Column(
        Integer,
        ForeignKey("reports.report_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    idempotency_key = Column(String(100), unique=True, nullable=False)
    progress_percent = Column(Integer, nullable=False, default=0, server_default=text("0"))
    stage = Column(String(100), nullable=True)
    attempt_count = Column(Integer, nullable=False, default=0, server_default=text("0"))
    max_attempts = Column(Integer, nullable=False, default=3, server_default=text("3"))
    worker_task_id = Column(String(255), nullable=True)
    error_code = Column(String(100), nullable=True)
    error_message = Column(Text, nullable=True)
    queued_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)
    cancel_requested_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    __table_args__ = (
        CheckConstraint(
            "job_type IN ('repository_sync', 'repository_analysis', "
            "'repository_insights', 'explanation_comparison', 'report_pdf')",
            name="ck_jobs_job_type",
        ),
        CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'failed', 'cancelled')",
            name="ck_jobs_status",
        ),
        CheckConstraint(
            "progress_percent >= 0 AND progress_percent <= 100",
            name="ck_jobs_progress_percent",
        ),
        Index("ix_jobs_status_created_at", "status", "created_at"),
        Index(
            "uq_jobs_active_repository_type",
            "repository_id",
            "job_type",
            unique=True,
            postgresql_where=text("status IN ('queued', 'running')"),
        ),
    )


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_user_id = Column(
        Integer,
        ForeignKey("users.user_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    action = Column(String(100), nullable=False, index=True)
    resource_type = Column(String(50), nullable=False)
    resource_id = Column(String(100), nullable=True)
    outcome = Column(String(30), nullable=False)
    event_metadata = Column("metadata", JSONB, nullable=False, default=dict)
    request_id = Column(String(100), nullable=True, index=True)
    ip_address = Column(String(45), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)


class GitHubData(Base):
    __tablename__ = "github_data"

    github_data_id = Column(Integer, primary_key=True, index=True)
    repository_id = Column(Integer, ForeignKey("repositories.repository_id", ondelete="CASCADE"), nullable=False)

    total_commits = Column(Integer, nullable=False, default=0)
    total_contributors = Column(Integer, nullable=False, default=0)
    total_branches = Column(Integer, nullable=False, default=0)

    commits_data = Column(JSONB, nullable=True)
    contributors_data = Column(JSONB, nullable=True)
    branches_data = Column(JSONB, nullable=True)
    readme_content = Column(Text, nullable=True)
    file_tree = Column(JSONB, nullable=True)

    collected_at = Column(DateTime(timezone=True), server_default=func.now())

    repository = relationship("Repository", back_populates="github_data")


class AnalysisResult(Base):
    __tablename__ = "analysis_results"

    analysis_id = Column(Integer, primary_key=True, index=True)
    repository_id = Column(Integer, ForeignKey("repositories.repository_id", ondelete="CASCADE"), nullable=False)
    snapshot_id = Column(UUID(as_uuid=True), ForeignKey("repository_snapshots.id", ondelete="RESTRICT"), nullable=True, index=True)

    contribution_score = Column(DECIMAL(5, 2), nullable=True)
    code_quality_score = Column(DECIMAL(5, 2), nullable=True)
    security_score = Column(DECIMAL(5, 2), nullable=True)
    final_score = Column(DECIMAL(5, 2), nullable=True)
    risk_level = Column(String(50), nullable=True)
    analyzed_date = Column(DateTime(timezone=True), server_default=func.now())

    repository = relationship("Repository", back_populates="analysis_results")
    snapshot = relationship("RepositorySnapshot", foreign_keys=[snapshot_id])
    findings = relationship("Finding", back_populates="analysis_result", cascade="all, delete")

    __table_args__ = (
        UniqueConstraint("repository_id", "snapshot_id", name="uq_analysis_results_repository_snapshot"),
    )


class Finding(Base):
    __tablename__ = "findings"

    finding_id = Column(Integer, primary_key=True, index=True)
    analysis_id = Column(Integer, ForeignKey("analysis_results.analysis_id", ondelete="CASCADE"), nullable=False)

    category = Column(String(50), nullable=True)
    severity = Column(String(50), nullable=True)
    title = Column(String(200), nullable=True)
    description = Column(Text, nullable=True)
    recommendation = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    analysis_result = relationship("AnalysisResult", back_populates="findings")


class ExplanationComparison(Base):
    __tablename__ = "explanation_comparisons"

    comparison_id = Column(Integer, primary_key=True, index=True)
    repository_id = Column(Integer, ForeignKey("repositories.repository_id", ondelete="CASCADE"), nullable=False, index=True)
    snapshot_id = Column(UUID(as_uuid=True), ForeignKey("repository_snapshots.id", ondelete="CASCADE"), nullable=False, index=True)
    explanation_text = Column(Text, nullable=False)
    results = Column(JSONB, nullable=False, default=list)
    limitations = Column(JSONB, nullable=False, default=list)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (Index("ix_explanation_comparisons_repository_snapshot", "repository_id", "snapshot_id"),)
    repository = relationship("Repository", back_populates="explanation_comparisons")
    snapshot = relationship("RepositorySnapshot", back_populates="explanation_comparisons", foreign_keys=[snapshot_id])


class Report(Base):
    __tablename__ = "reports"

    report_id = Column(Integer, primary_key=True, index=True)
    repository_id = Column(Integer, ForeignKey("repositories.repository_id", ondelete="CASCADE"), nullable=False)
    snapshot_id = Column(UUID(as_uuid=True), ForeignKey("repository_snapshots.id", ondelete="SET NULL"), nullable=True, index=True)
    analysis_id = Column(Integer, ForeignKey("analysis_results.analysis_id", ondelete="SET NULL"), nullable=True, index=True)
    explanation_comparison_id = Column(Integer, ForeignKey("explanation_comparisons.comparison_id", ondelete="SET NULL"), nullable=True, index=True)

    report_title = Column(String(200), nullable=True)
    summary = Column(Text, nullable=True)
    content = Column(JSONB, nullable=False, default=dict)
    status = Column(String(30), nullable=False, default="draft", server_default=text("'draft'"))
    submitted_at = Column(DateTime(timezone=True), nullable=True)
    assigned_reviewer_user_id = Column(Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True, index=True)
    reviewed_by_user_id = Column(Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True, index=True)
    review_comment = Column(Text, nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    generated_date = Column(DateTime(timezone=True), server_default=func.now())

    repository = relationship("Repository", back_populates="reports")
    snapshot = relationship("RepositorySnapshot", foreign_keys=[snapshot_id])
    analysis = relationship("AnalysisResult", foreign_keys=[analysis_id])
    explanation_comparison = relationship("ExplanationComparison", foreign_keys=[explanation_comparison_id])
    reviewed_by = relationship("User", foreign_keys=[reviewed_by_user_id])
    assigned_reviewer = relationship("User", foreign_keys=[assigned_reviewer_user_id])

    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'submitted', 'approved', 'rejected', 'changes_requested')",
            name="ck_reports_status",
        ),
    )


class RecruitmentJob(Base):
    __tablename__ = "recruitment_jobs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    hr_user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(160), nullable=False)
    company_name = Column(String(160), nullable=False)
    location = Column(String(160), nullable=True)
    description = Column(Text, nullable=False)
    status = Column(String(20), nullable=False, default="open", server_default=text("'open'"))
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    hr_user = relationship("User", foreign_keys=[hr_user_id])
    applications = relationship("JobApplication", back_populates="job", cascade="all, delete-orphan")

    __table_args__ = (CheckConstraint("status IN ('open', 'closed')", name="ck_recruitment_jobs_status"),)


class JobApplication(Base):
    __tablename__ = "job_applications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id = Column(UUID(as_uuid=True), ForeignKey("recruitment_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    applicant_user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    cv_url = Column(Text, nullable=False)
    portfolio_url = Column(Text, nullable=True)
    cover_note = Column(Text, nullable=True)
    status = Column(String(30), nullable=False, default="submitted", server_default=text("'submitted'"))
    reviewer_note = Column(Text, nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    job = relationship("RecruitmentJob", back_populates="applications")
    applicant = relationship("User", foreign_keys=[applicant_user_id])
    repositories = relationship("ApplicationRepository", back_populates="application", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("job_id", "applicant_user_id", name="uq_job_applications_job_applicant"),
        CheckConstraint("status IN ('submitted', 'under_review', 'interview_invited', 'rejected')", name="ck_job_applications_status"),
    )


class ApplicationRepository(Base):
    __tablename__ = "application_repositories"

    id = Column(Integer, primary_key=True)
    application_id = Column(UUID(as_uuid=True), ForeignKey("job_applications.id", ondelete="CASCADE"), nullable=False, index=True)
    repository_id = Column(Integer, ForeignKey("repositories.repository_id", ondelete="RESTRICT"), nullable=False, index=True)

    application = relationship("JobApplication", back_populates="repositories")
    repository = relationship("Repository", foreign_keys=[repository_id])
    __table_args__ = (UniqueConstraint("application_id", "repository_id", name="uq_application_repositories_application_repository"),)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    notification_type = Column(String(60), nullable=False)
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    link = Column(String(300), nullable=True)
    read_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    user = relationship("User", foreign_keys=[user_id])
