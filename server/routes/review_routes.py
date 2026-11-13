"""HR/reviewer access to submitted, evidence-bound reports."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Report, Repository, User
from app.schemas import ReviewDecisionRequest
from services.auth_service import add_audit_event, get_current_user, utc_now
from services.authorization_service import require_roles

router = APIRouter()


def review_response(report: Report) -> dict:
    repository = report.repository
    return {
        "report_id": report.report_id,
        "repository_id": repository.public_id,
        "repository_name": repository.repository_name,
        "owner_name": repository.owner_name,
        "developer_name": repository.owner.name,
        "report_title": report.report_title,
        "summary": report.summary,
        "status": report.status,
        "submitted_at": report.submitted_at,
        "assigned_reviewer": report.assigned_reviewer.name if report.assigned_reviewer else None,
        "reviewed_at": report.reviewed_at,
        "review_comment": report.review_comment,
        "reviewed_by": report.reviewed_by.name if report.reviewed_by else None,
        "generated_date": report.generated_date,
        "content": report.content,
    }


def get_reviewable_report(report_id: int, current_user: User, db: Session) -> Report:
    report = db.query(Report).filter(Report.report_id == report_id).first()
    if not report or report.status == "draft":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submitted report not found")
    if report.repository.user_id == current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You cannot review your own report")
    if current_user.role == "reviewer" and report.assigned_reviewer_user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This report is assigned to another HR reviewer")
    return report


@router.get("/queue")
def review_queue(
    current_user: User = Depends(require_roles("reviewer", "administrator")),
    db: Session = Depends(get_db),
):
    query = db.query(Report).join(Repository).filter(Report.status == "submitted")
    if current_user.role == "reviewer":
        query = query.filter(
            Repository.user_id != current_user.user_id,
            Report.assigned_reviewer_user_id == current_user.user_id,
        )
    reports = query.order_by(Report.submitted_at.asc(), Report.report_id.asc()).all()
    return {"items": [review_response(report) for report in reports]}


@router.get("/reviewers")
def available_reviewers(
    _: User = Depends(require_roles("developer")),
    db: Session = Depends(get_db),
):
    reviewers = db.query(User).filter(User.role == "reviewer", User.status == "active").order_by(User.name.asc()).all()
    return {"items": [{"user_id": user.public_id, "name": user.name, "email": user.email} for user in reviewers]}


@router.get("/{report_id}")
def get_review_report(
    report_id: int,
    current_user: User = Depends(require_roles("reviewer", "administrator")),
    db: Session = Depends(get_db),
):
    return review_response(get_reviewable_report(report_id, current_user, db))


@router.post("/{report_id}/decision")
def decide_report(
    report_id: int,
    payload: ReviewDecisionRequest,
    current_user: User = Depends(require_roles("reviewer", "administrator")),
    db: Session = Depends(get_db),
):
    report = get_reviewable_report(report_id, current_user, db)
    if report.status != "submitted":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This report already has a review decision")
    report.status = payload.decision
    report.reviewed_by_user_id = current_user.user_id
    report.review_comment = payload.comment.strip() or None
    report.reviewed_at = utc_now()
    add_audit_event(
        db,
        action="report.review_decision",
        outcome="success",
        actor_user=current_user,
        resource_type="report",
        resource_id=str(report.report_id),
        metadata={"decision": payload.decision},
    )
    db.commit()
    db.refresh(report)
    return review_response(report)
