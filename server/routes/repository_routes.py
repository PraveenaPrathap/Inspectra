from __future__ import annotations

import math
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Repository, User
from app.schemas import (
    PaginationMeta,
    RepositoryCreateRequest,
    RepositoryListResponse,
    RepositoryResponse,
)
from services.auth_service import add_audit_event, get_current_user, utc_now
from services.authorization_service import get_authorized_repository
from services.github_service import InvalidGitHubUrl, canonicalize_github_url


router = APIRouter()
REPOSITORY_STATUSES = {
    "submitted",
    "collecting",
    "ready",
    "collection_failed",
    "analyzing",
    "completed",
    "analysis_failed",
}


def repository_response(repository: Repository) -> RepositoryResponse:
    return RepositoryResponse(
        repository_id=repository.public_id,
        owner_user_id=repository.owner.public_id,
        repository_url=repository.repository_url,
        repository_name=repository.repository_name or "",
        owner_name=repository.owner_name or "",
        github_repository_id=repository.github_repository_id,
        visibility=repository.visibility,
        default_branch=repository.default_branch,
        primary_language=repository.language,
        status=repository.status,
        last_synchronized_at=repository.last_synchronized_at,
        last_error_code=repository.last_error_code,
        last_error_message=repository.last_error_message,
        submitted_at=repository.submitted_date,
        updated_at=repository.updated_at,
    )


def request_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post(
    "",
    response_model=RepositoryResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_repository(
    form_data: RepositoryCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        reference = canonicalize_github_url(form_data.github_url)
    except InvalidGitHubUrl as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    duplicate = (
        db.query(Repository)
        .filter(
            Repository.user_id == current_user.user_id,
            Repository.deleted_at.is_(None),
            or_(
                Repository.canonical_key == reference.canonical_key,
                func.lower(Repository.repository_url)
                == reference.canonical_url.lower(),
            ),
        )
        .first()
    )
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Repository already submitted",
        )

    repository = Repository(
        user_id=current_user.user_id,
        repository_url=reference.canonical_url,
        canonical_key=reference.canonical_key,
        repository_name=reference.repository,
        owner_name=reference.owner,
        visibility="public",
        status="submitted",
    )
    db.add(repository)
    try:
        db.flush()
        add_audit_event(
            db,
            action="repository.create",
            outcome="success",
            actor_user=current_user,
            resource_type="repository",
            resource_id=str(repository.public_id),
            metadata={"canonical_key": reference.canonical_key},
            request_id=request.headers.get("X-Request-ID"),
            ip_address=request_ip(request),
        )
        db.commit()
        db.refresh(repository)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Repository already submitted",
        ) from exc

    return repository_response(repository)


@router.get("", response_model=RepositoryListResponse)
def list_repositories(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    repository_status: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None, min_length=1, max_length=200),
    owner_user_id: UUID | None = None,
    sort: Literal[
        "submitted_at",
        "updated_at",
        "repository_name",
        "status",
    ] = "submitted_at",
    order: Literal["asc", "desc"] = "desc",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if repository_status and repository_status not in REPOSITORY_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid repository status",
        )
    if owner_user_id and current_user.role != "administrator":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators can filter by owner",
        )

    query = db.query(Repository).filter(Repository.deleted_at.is_(None))
    if current_user.role != "administrator":
        query = query.filter(Repository.user_id == current_user.user_id)
    elif owner_user_id:
        query = query.join(User).filter(User.public_id == owner_user_id)

    if repository_status:
        query = query.filter(Repository.status == repository_status)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Repository.repository_name.ilike(pattern),
                Repository.owner_name.ilike(pattern),
                Repository.repository_url.ilike(pattern),
            )
        )

    total_items = query.count()
    sort_columns = {
        "submitted_at": Repository.submitted_date,
        "updated_at": Repository.updated_at,
        "repository_name": Repository.repository_name,
        "status": Repository.status,
    }
    sort_column = sort_columns[sort]
    ordering = sort_column.asc() if order == "asc" else sort_column.desc()
    repositories = (
        query.order_by(ordering, Repository.repository_id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return RepositoryListResponse(
        items=[repository_response(repository) for repository in repositories],
        pagination=PaginationMeta(
            page=page,
            page_size=page_size,
            total_items=total_items,
            total_pages=math.ceil(total_items / page_size)
            if total_items
            else 0,
        ),
    )


@router.get("/{repository_id}", response_model=RepositoryResponse)
def get_repository(
    repository_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    repository = get_authorized_repository(
        repository_id,
        current_user,
        db,
    )
    return repository_response(repository)


@router.delete(
    "/{repository_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_repository(
    repository_id: UUID,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    repository = get_authorized_repository(
        repository_id,
        current_user,
        db,
    )
    repository.deleted_at = utc_now()
    add_audit_event(
        db,
        action="repository.delete",
        outcome="success",
        actor_user=current_user,
        resource_type="repository",
        resource_id=str(repository.public_id),
        metadata={"soft_delete": True},
        request_id=request.headers.get("X-Request-ID"),
        ip_address=request_ip(request),
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
