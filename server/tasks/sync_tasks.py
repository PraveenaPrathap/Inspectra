from __future__ import annotations

from uuid import UUID

from celery.exceptions import MaxRetriesExceededError

from app.config import get_settings
from app.database import SessionLocal
from app.models import AuditEvent, Job, Repository, RepositorySnapshot
from services.auth_service import utc_now
from services.github_client import (
    GitHubClient,
    GitHubClientError,
    GitHubRateLimitError,
)
from tasks.celery_app import celery_app


settings = get_settings()


def mark_sync_failed(job_id: UUID, error: GitHubClientError | Exception) -> None:
    with SessionLocal() as db:
        job = db.query(Job).filter(Job.id == job_id).first()
        if job is None:
            return
        repository = (
            db.query(Repository)
            .filter(Repository.repository_id == job.repository_id)
            .first()
        )
        job.status = "failed"
        job.stage = "failed"
        job.error_code = getattr(error, "error_code", "sync_internal_error")
        job.error_message = str(error)[:1_000] or "Repository synchronization failed"
        job.finished_at = utc_now()
        if repository and repository.deleted_at is None:
            repository.status = "collection_failed"
            repository.last_error_code = job.error_code
            repository.last_error_message = job.error_message
        db.add(
            AuditEvent(
                actor_user_id=None,
                action="repository.sync",
                resource_type="repository",
                resource_id=str(repository.public_id) if repository else None,
                outcome="failure",
                event_metadata={
                    "job_id": str(job.id),
                    "error_code": job.error_code,
                },
            )
        )
        db.commit()


def run_repository_sync(
    job_id: UUID,
    *,
    github_client: GitHubClient | None = None,
) -> UUID:
    with SessionLocal() as db:
        job = db.query(Job).filter(Job.id == job_id).first()
        if job is None:
            raise RuntimeError("Synchronization job not found")
        repository = (
            db.query(Repository)
            .filter(Repository.repository_id == job.repository_id)
            .first()
        )
        if repository is None or repository.deleted_at is not None:
            raise RuntimeError("Repository not found")
        if job.status == "cancelled":
            return job.id

        job.status = "running"
        job.stage = "collecting_metadata"
        job.started_at = job.started_at or utc_now()
        job.attempt_count += 1
        job.progress_percent = 5
        job.error_code = None
        job.error_message = None
        repository.status = "collecting"
        repository.last_error_code = None
        repository.last_error_message = None
        owner = repository.owner_name or ""
        name = repository.repository_name or ""
        db.commit()

    owns_client = github_client is None
    client = github_client or GitHubClient()
    try:
        collected = client.collect_repository(owner, name)
    finally:
        if owns_client:
            client.close()

    with SessionLocal() as db:
        job = db.query(Job).filter(Job.id == job_id).first()
        if job is None:
            raise RuntimeError("Synchronization job disappeared")
        repository = (
            db.query(Repository)
            .filter(Repository.repository_id == job.repository_id)
            .first()
        )
        if repository is None or repository.deleted_at is not None:
            raise RuntimeError("Repository not found")
        if job.cancel_requested_at is not None:
            job.status = "cancelled"
            job.stage = "cancelled"
            job.finished_at = utc_now()
            repository.status = "submitted"
            db.commit()
            return job.id

        job.stage = "persisting_snapshot"
        job.progress_percent = 90
        snapshot = (
            db.query(RepositorySnapshot)
            .filter(
                RepositorySnapshot.repository_id == repository.repository_id,
                RepositorySnapshot.commit_sha == collected.commit_sha,
            )
            .first()
        )
        if snapshot is None:
            snapshot = RepositorySnapshot(
                repository_id=repository.repository_id,
                github_repository_id=collected.github_repository_id,
                commit_sha=collected.commit_sha,
                default_branch=collected.default_branch,
                github_metadata=collected.metadata,
                languages=collected.languages,
                branches=collected.branches,
                commits=collected.commits,
                contributors=collected.contributors,
                pull_requests=collected.pull_requests,
                reviews=collected.reviews,
                workflows=collected.workflows,
                file_tree=collected.file_tree,
                source_files=collected.source_files,
                readme_text=collected.readme_text,
                collected_at=utc_now(),
                collector_version=(
                    "github-rest-" + settings.github_api_version
                ),
                coverage=collected.coverage,
            )
            db.add(snapshot)
            db.flush()

        repository.github_repository_id = collected.github_repository_id
        repository.repository_url = collected.canonical_url
        repository.owner_name = collected.owner
        repository.repository_name = collected.name
        repository.visibility = collected.visibility
        repository.default_branch = collected.default_branch
        repository.language = collected.primary_language
        repository.latest_snapshot_id = snapshot.id
        repository.last_synchronized_at = snapshot.collected_at
        repository.status = "ready"
        repository.last_error_code = None
        repository.last_error_message = None

        job.status = "completed"
        job.stage = "completed"
        job.progress_percent = 100
        job.finished_at = utc_now()
        db.add(
            AuditEvent(
                actor_user_id=None,
                action="repository.sync",
                resource_type="repository",
                resource_id=str(repository.public_id),
                outcome="success",
                event_metadata={
                    "job_id": str(job.id),
                    "snapshot_id": str(snapshot.id),
                    "commit_sha": snapshot.commit_sha,
                },
            )
        )
        db.commit()
        return job.id


@celery_app.task(
    bind=True,
    name="inspectra.repository_sync",
    max_retries=settings.github_max_retries,
)
def sync_repository_task(self, job_id: str) -> str:
    parsed_job_id = UUID(job_id)
    try:
        run_repository_sync(parsed_job_id)
        return job_id
    except GitHubClientError as exc:
        if exc.retryable and self.request.retries < self.max_retries:
            countdown = (
                exc.retry_after
                if isinstance(exc, GitHubRateLimitError)
                else min(
                    2 ** (self.request.retries + 1),
                    settings.github_max_retry_delay_seconds,
                )
            )
            try:
                raise self.retry(exc=exc, countdown=countdown)
            except MaxRetriesExceededError:
                pass
        mark_sync_failed(parsed_job_id, exc)
        raise
    except Exception as exc:
        mark_sync_failed(parsed_job_id, exc)
        raise
