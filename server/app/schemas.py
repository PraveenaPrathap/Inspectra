from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    password_confirmation: str = Field(min_length=12, max_length=128)

    @model_validator(mode="after")
    def passwords_match(self):
        if self.password != self.password_confirmation:
            raise ValueError("Passwords do not match")
        return self


class HRRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    password_confirmation: str = Field(min_length=12, max_length=128)

    @model_validator(mode="after")
    def passwords_match(self):
        if self.password != self.password_confirmation:
            raise ValueError("Passwords do not match")
        return self


class QuickCheckRequest(BaseModel):
    github_url: str = Field(min_length=1, max_length=500)


class RecruitmentJobRequest(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    company_name: str = Field(min_length=2, max_length=160)
    location: str | None = Field(default=None, max_length=160)
    description: str = Field(min_length=20, max_length=8_000)


class JobApplicationRequest(BaseModel):
    cv_url: str = Field(min_length=5, max_length=2_000)
    portfolio_url: str | None = Field(default=None, max_length=2_000)
    cover_note: str | None = Field(default=None, max_length=4_000)
    repository_ids: list[UUID] = Field(min_length=1, max_length=5)


class CVUploadRequest(BaseModel):
    file_name: str = Field(min_length=1, max_length=255)
    content_base64: str = Field(min_length=1, max_length=7_000_000)


class ApplicationDecisionRequest(BaseModel):
    decision: Literal["interview_invited", "rejected"]
    reviewer_note: str = Field(default="", max_length=4_000)


class RefreshRequest(BaseModel):
    refresh_token: str | None = None


class ExplanationComparisonRequest(BaseModel):
    explanation: str = Field(min_length=20, max_length=10_000)


class ReviewDecisionRequest(BaseModel):
    decision: Literal["approved", "rejected", "changes_requested"]
    comment: str = Field(default="", max_length=4_000)

    @model_validator(mode="after")
    def decision_comment_is_present(self):
        if self.decision in {"rejected", "changes_requested"} and not self.comment.strip():
            raise ValueError("A comment is required when rejecting a report or requesting changes")
        return self


class ReportSubmissionRequest(BaseModel):
    reviewer_id: UUID


class AdminUserUpdateRequest(BaseModel):
    role: Literal["developer", "reviewer", "administrator"] | None = None
    status: Literal["pending", "active", "inactive"] | None = None

    @model_validator(mode="after")
    def at_least_one_change_is_present(self):
        if self.role is None and self.status is None:
            raise ValueError("Provide a role or status change")
        return self


class ProfileUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    github_username: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
        pattern=r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$",
    )


class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=12, max_length=128)
    new_password_confirmation: str = Field(min_length=12, max_length=128)

    @model_validator(mode="after")
    def passwords_match(self):
        if self.new_password != self.new_password_confirmation:
            raise ValueError("New passwords do not match")
        if self.current_password == self.new_password:
            raise ValueError("New password must be different")
        return self


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: UUID
    name: str
    email: str
    role: str
    status: str
    github_username: str | None
    github_identity_status: str
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse


class SessionResponse(BaseModel):
    session_id: UUID
    created_at: datetime
    expires_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None
    user_agent: str | None
    ip_address: str | None
    current: bool


class RepositoryCreateRequest(BaseModel):
    github_url: str = Field(min_length=1, max_length=500)


class RepositoryResponse(BaseModel):
    repository_id: UUID
    owner_user_id: UUID
    repository_url: str
    repository_name: str
    owner_name: str
    github_repository_id: int | None
    visibility: str
    default_branch: str | None
    primary_language: str | None
    status: str
    last_synchronized_at: datetime | None
    last_error_code: str | None
    last_error_message: str | None
    submitted_at: datetime
    updated_at: datetime


class PaginationMeta(BaseModel):
    page: int
    page_size: int
    total_items: int
    total_pages: int


class RepositoryListResponse(BaseModel):
    items: list[RepositoryResponse]
    pagination: PaginationMeta


class JobResponse(BaseModel):
    job_id: UUID
    job_type: str
    status: str
    resource_id: UUID | None
    progress_percent: int
    stage: str | None
    attempt_count: int
    error_code: str | None
    error_message: str | None
    queued_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class RepositorySnapshotSummary(BaseModel):
    snapshot_id: UUID
    repository_id: UUID
    commit_sha: str
    default_branch: str
    github_repository_id: int
    collected_at: datetime
    collector_version: str
    metadata: dict
    coverage: dict
