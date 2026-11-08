"""Administrator-only operational and role-management endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AuditEvent, Job, Report, Repository, User
from app.schemas import AdminUserUpdateRequest
from services.auth_service import add_audit_event, get_current_user
from services.authorization_service import require_roles

router = APIRouter()


def user_response(user: User) -> dict:
    return {
        "user_id": user.public_id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "status": user.status,
        "created_at": user.created_at,
    }


@router.get("/overview")
def admin_overview(
    _: User = Depends(require_roles("administrator")),
    db: Session = Depends(get_db),
):
    def count(model, *filters) -> int:
        return db.query(func.count()).select_from(model).filter(*filters).scalar() or 0

    return {
        "users": {
            "total": count(User),
            "developers": count(User, User.role == "developer"),
            "reviewers": count(User, User.role == "reviewer"),
            "administrators": count(User, User.role == "administrator"),
            "inactive": count(User, User.status == "inactive"),
        },
        "repositories": {
            "total": count(Repository, Repository.deleted_at.is_(None)),
            "ready": count(Repository, Repository.deleted_at.is_(None), Repository.status.in_(["ready", "completed"])),
            "in_progress": count(Repository, Repository.deleted_at.is_(None), Repository.status.in_(["submitted", "collecting", "analyzing"])),
            "failed": count(Repository, Repository.deleted_at.is_(None), Repository.status.in_(["collection_failed", "analysis_failed"])),
        },
        "reports": {
            "total": count(Report),
            "submitted": count(Report, Report.status == "submitted"),
            "approved": count(Report, Report.status == "approved"),
            "changes_requested": count(Report, Report.status == "changes_requested"),
            "rejected": count(Report, Report.status == "rejected"),
        },
        "jobs": {
            "active": count(Job, Job.status.in_(["queued", "running"])),
            "failed": count(Job, Job.status == "failed"),
        },
    }


@router.get("/users")
def list_users(
    _: User = Depends(require_roles("administrator")),
    db: Session = Depends(get_db),
):
    users = db.query(User).order_by(User.created_at.desc(), User.user_id.desc()).all()
    return {"items": [user_response(user) for user in users]}


@router.patch("/users/{user_id}")
def update_user(
    user_id: str,
    payload: AdminUserUpdateRequest,
    current_user: User = Depends(require_roles("administrator")),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.public_id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.user_id == current_user.user_id and (payload.role not in {None, "administrator"} or payload.status == "inactive"):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You cannot remove your own administrator access")
    changed = {}
    if payload.role is not None and payload.role != user.role:
        changed["role"] = {"from": user.role, "to": payload.role}
        user.role = payload.role
    if payload.status is not None and payload.status != user.status:
        changed["status"] = {"from": user.status, "to": payload.status}
        user.status = payload.status
    if changed:
        add_audit_event(
            db,
            action="admin.user_update",
            outcome="success",
            actor_user=current_user,
            resource_type="user",
            resource_id=str(user.public_id),
            metadata=changed,
        )
        db.commit()
        db.refresh(user)
    return user_response(user)


@router.get("/jobs")
def list_jobs(
    _: User = Depends(require_roles("administrator")),
    db: Session = Depends(get_db),
):
    jobs = db.query(Job).order_by(Job.created_at.desc()).limit(100).all()
    repository_ids = {job.repository_id for job in jobs if job.repository_id}
    repositories = {
        item.repository_id: item
        for item in db.query(Repository).filter(Repository.repository_id.in_(repository_ids)).all()
    } if repository_ids else {}
    return {"items": [{
        "job_id": job.id,
        "job_type": job.job_type,
        "status": job.status,
        "progress_percent": job.progress_percent,
        "stage": job.stage,
        "error_code": job.error_code,
        "created_at": job.created_at,
        "repository_id": repositories[job.repository_id].public_id if job.repository_id in repositories else None,
    } for job in jobs]}


@router.get("/audit-events")
def list_audit_events(
    _: User = Depends(require_roles("administrator")),
    db: Session = Depends(get_db),
):
    events = db.query(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(100).all()
    users = {
        user.user_id: user.name
        for user in db.query(User).filter(User.user_id.in_({event.actor_user_id for event in events if event.actor_user_id})).all()
    }
    return {"items": [{
        "id": str(event.id),
        "action": event.action,
        "outcome": event.outcome,
        "resource_type": event.resource_type,
        "resource_id": event.resource_id,
        "actor_name": users.get(event.actor_user_id),
        "created_at": event.created_at,
    } for event in events]}
