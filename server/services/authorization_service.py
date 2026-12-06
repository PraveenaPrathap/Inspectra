from __future__ import annotations

from collections.abc import Callable
from uuid import UUID

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ApplicationRepository, JobApplication, RecruitmentJob, Repository, User
from services.auth_service import get_current_user


def require_roles(*allowed_roles: str) -> Callable:
    allowed = set(allowed_roles)

    def dependency(
        current_user: User = Depends(get_current_user),
    ) -> User:
        if current_user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return current_user

    return dependency


def can_access_repository(user: User, repository: Repository) -> bool:
    return (
        user.role == "administrator"
        or repository.user_id == user.user_id
    )


def get_authorized_repository(
    repository_id: UUID,
    user: User,
    db: Session,
    *,
    include_deleted: bool = False,
) -> Repository:
    query = db.query(Repository).filter(
        Repository.public_id == repository_id
    )
    if not include_deleted:
        query = query.filter(Repository.deleted_at.is_(None))
    repository = query.first()

    if repository is None:
        # Avoid confirming whether another user's repository exists.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found",
        )

    reviewer_access = (
        user.role == "reviewer"
        and db.query(ApplicationRepository)
        .join(JobApplication)
        .join(RecruitmentJob)
        .filter(
            ApplicationRepository.repository_id == repository.repository_id,
            RecruitmentJob.hr_user_id == user.user_id,
        )
        .first()
        is not None
    )
    if not can_access_repository(user, repository) and not reviewer_access:
        # Avoid confirming whether another user's repository exists.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found",
        )
    return repository


def repository_access_dependency(
    repository_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Repository:
    return get_authorized_repository(
        repository_id,
        current_user,
        db,
    )
