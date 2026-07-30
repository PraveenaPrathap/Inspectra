from __future__ import annotations

import hashlib
import uuid
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Job, RepositorySnapshot, User
from app.schemas import JobResponse, RepositorySnapshotSummary
from services.auth_service import add_audit_event, get_current_user
from services.authorization_service import get_authorized_repository
from tasks.sync_tasks import mark_sync_failed, sync_repository_task


router = APIRouter()


def job_response(job: Job, repository_public_id: UUID | None) -> JobResponse:
    return JobResponse(
        job_id=job.id,
        job_type=job.job_type,
        status=job.status,
        resource_id=repository_public_id,
        progress_percent=job.progress_percent,
        stage=job.stage,
        attempt_count=job.attempt_count,
        error_code=job.error_code,
        error_message=job.error_message,
        queued_at=job.queued_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
    )


def latest_snapshot_or_404(
    repository_id: UUID,
    current_user: User,
    db: Session,
):
    repository = get_authorized_repository(
        repository_id,
        current_user,
        db,
    )
    if repository.latest_snapshot_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository snapshot not found",
        )
    snapshot = (
        db.query(RepositorySnapshot)
        .filter(RepositorySnapshot.id == repository.latest_snapshot_id)
        .first()
    )
    if snapshot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository snapshot not found",
        )
    return repository, snapshot


@router.post(
    "/{repository_id}/sync",
    response_model=JobResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def start_synchronization(
    repository_id: UUID,
    request: Request,
    idempotency_key: str | None = Header(
        default=None,
        alias="Idempotency-Key",
        max_length=60,
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    repository = get_authorized_repository(
        repository_id,
        current_user,
        db,
    )
    active_job = (
        db.query(Job)
        .filter(
            Job.repository_id == repository.repository_id,
            Job.job_type == "repository_sync",
            Job.status.in_(("queued", "running")),
        )
        .order_by(Job.created_at.desc())
        .first()
    )
    if active_job:
        return job_response(active_job, repository.public_id)

    key_material = idempotency_key or str(uuid.uuid4())
    key_digest = hashlib.sha256(key_material.encode("utf-8")).hexdigest()[:32]
    stored_key = (
        f"repository_sync:{repository.public_id}:{key_digest}"
    )
    existing_idempotent_job = (
        db.query(Job)
        .filter(Job.idempotency_key == stored_key)
        .first()
    )
    if existing_idempotent_job:
        return job_response(
            existing_idempotent_job,
            repository.public_id,
        )

    job = Job(
        job_type="repository_sync",
        status="queued",
        requested_by_user_id=current_user.user_id,
        repository_id=repository.repository_id,
        idempotency_key=stored_key,
        progress_percent=0,
        stage="queued",
    )
    repository.status = "collecting"
    db.add(job)
    try:
        db.flush()
        add_audit_event(
            db,
            action="repository.sync_queue",
            outcome="success",
            actor_user=current_user,
            resource_type="repository",
            resource_id=str(repository.public_id),
            metadata={"job_id": str(job.id)},
            request_id=request.headers.get("X-Request-ID"),
            ip_address=request.client.host if request.client else None,
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Repository synchronization is already active",
        ) from exc

    try:
        task_result = sync_repository_task.delay(str(job.id))
        job.worker_task_id = task_result.id
        db.commit()
    except Exception as exc:
        mark_sync_failed(job.id, RuntimeError("Background queue unavailable"))
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Background job queue is unavailable",
        ) from exc

    db.refresh(job)
    return job_response(job, repository.public_id)


@router.get(
    "/{repository_id}/sync-status",
    response_model=JobResponse,
)
def synchronization_status(
    repository_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    repository = get_authorized_repository(
        repository_id,
        current_user,
        db,
    )
    job = (
        db.query(Job)
        .filter(
            Job.repository_id == repository.repository_id,
            Job.job_type == "repository_sync",
        )
        .order_by(Job.created_at.desc())
        .first()
    )
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Synchronization job not found",
        )
    return job_response(job, repository.public_id)


@router.get(
    "/{repository_id}/github",
    response_model=RepositorySnapshotSummary,
)
def github_summary(
    repository_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    repository, snapshot = latest_snapshot_or_404(
        repository_id,
        current_user,
        db,
    )
    return RepositorySnapshotSummary(
        snapshot_id=snapshot.id,
        repository_id=repository.public_id,
        commit_sha=snapshot.commit_sha,
        default_branch=snapshot.default_branch,
        github_repository_id=snapshot.github_repository_id,
        collected_at=snapshot.collected_at,
        collector_version=snapshot.collector_version,
        metadata=snapshot.github_metadata,
        coverage=snapshot.coverage,
    )


@router.get("/{repository_id}/github/commits")
def github_commits(
    repository_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _, snapshot = latest_snapshot_or_404(repository_id, current_user, db)
    return {"items": snapshot.commits}


@router.get("/{repository_id}/github/contributors")
def github_contributors(
    repository_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _, snapshot = latest_snapshot_or_404(repository_id, current_user, db)
    return {"items": snapshot.contributors}


@router.get("/{repository_id}/github/branches")
def github_branches(
    repository_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _, snapshot = latest_snapshot_or_404(repository_id, current_user, db)
    return {"items": snapshot.branches}


@router.get("/{repository_id}/github/languages")
def github_languages(
    repository_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _, snapshot = latest_snapshot_or_404(repository_id, current_user, db)
    return {"languages": snapshot.languages}


@router.get("/{repository_id}/github/pull-requests")
def github_pull_requests(
    repository_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _, snapshot = latest_snapshot_or_404(repository_id, current_user, db)
    return {
        "items": snapshot.pull_requests,
        "reviews": snapshot.reviews,
    }


@router.get("/{repository_id}/github/files")
def github_files(
    repository_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _, snapshot = latest_snapshot_or_404(repository_id, current_user, db)
    return snapshot.file_tree


@router.get("/{repository_id}/github/readme")
def github_readme(
    repository_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _, snapshot = latest_snapshot_or_404(repository_id, current_user, db)
    return {"readme_text": snapshot.readme_text}
