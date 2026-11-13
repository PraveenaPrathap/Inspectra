from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AnalysisResult, ExplanationComparison, Report, Repository, User
from app.schemas import ReportSubmissionRequest
from services.auth_service import add_audit_event, get_current_user, utc_now
from services.authorization_service import get_authorized_repository, require_roles
from services.report_service import build_report_content, build_report_summary

router = APIRouter()


def report_response(report: Report, repository_id: UUID) -> dict:
    return {
        "report_id": report.report_id,
        "repository_id": repository_id,
        "report_title": report.report_title,
        "summary": report.summary,
        "snapshot_id": str(report.snapshot_id) if report.snapshot_id else None,
        "analysis_id": report.analysis_id,
        "explanation_comparison_id": report.explanation_comparison_id,
        "status": report.status,
        "submitted_at": report.submitted_at,
        "assigned_reviewer_id": str(report.assigned_reviewer.public_id) if report.assigned_reviewer else None,
        "assigned_reviewer": report.assigned_reviewer.name if report.assigned_reviewer else None,
        "reviewed_at": report.reviewed_at,
        "review_comment": report.review_comment,
        "reviewed_by": report.reviewed_by.name if report.reviewed_by else None,
        "generated_date": report.generated_date,
        "content": report.content,
    }


@router.post("/{repository_id}/generate")
def generate_report(repository_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    repo = get_authorized_repository(repository_id, current_user, db)
    analysis = (
        db.query(AnalysisResult)
        .filter(AnalysisResult.repository_id == repo.repository_id)
        .order_by(AnalysisResult.analyzed_date.desc())
        .first()
    )
    if not analysis:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Run an analysis before generating a report")
    snapshot = analysis.snapshot or repo.latest_snapshot
    comparison = None
    if snapshot:
        comparison = (
            db.query(ExplanationComparison)
            .filter(
                ExplanationComparison.repository_id == repo.repository_id,
                ExplanationComparison.snapshot_id == snapshot.id,
            )
            .order_by(ExplanationComparison.created_at.desc())
            .first()
        )
    content = build_report_content(repo, analysis, snapshot, comparison)
    report = Report(
        repository_id=repo.repository_id,
        snapshot_id=snapshot.id if snapshot else None,
        analysis_id=analysis.analysis_id,
        explanation_comparison_id=comparison.comparison_id if comparison else None,
        report_title=f"Inspectra project report — {repo.owner_name}/{repo.repository_name}",
        summary=build_report_summary(content),
        content=content,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report_response(report, repo.public_id)


@router.get("/{repository_id}")
def get_report(repository_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    repo = get_authorized_repository(repository_id, current_user, db)

    report = db.query(Report).filter(Report.repository_id == repo.repository_id).order_by(Report.generated_date.desc()).first()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    return report_response(report, repo.public_id)


@router.get("/{repository_id}/history")
def report_history(repository_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    repo = get_authorized_repository(repository_id, current_user, db)
    reports = db.query(Report).filter(Report.repository_id == repo.repository_id).order_by(Report.generated_date.desc()).all()
    return {"items": [report_response(report, repo.public_id) for report in reports]}


@router.post("/{repository_id}/submit")
def submit_report_for_review(
    repository_id: UUID,
    payload: ReportSubmissionRequest,
    current_user: User = Depends(require_roles("developer")),
    db: Session = Depends(get_db),
):
    repo = get_authorized_repository(repository_id, current_user, db)
    report = (
        db.query(Report)
        .filter(Report.repository_id == repo.repository_id)
        .order_by(Report.generated_date.desc())
        .first()
    )
    if not report:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Generate a report before submitting it for review")
    reviewer = db.query(User).filter(
        User.public_id == payload.reviewer_id,
        User.role == "reviewer",
        User.status == "active",
    ).first()
    if not reviewer:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Select an active HR reviewer")
    if report.status == "submitted":
        if report.assigned_reviewer_user_id is None:
            report.assigned_reviewer_user_id = reviewer.user_id
            add_audit_event(
                db,
                action="report.assign_reviewer",
                outcome="success",
                actor_user=current_user,
                resource_type="report",
                resource_id=str(report.report_id),
                metadata={"reviewer_id": str(reviewer.public_id)},
            )
            db.commit()
            db.refresh(report)
            return report_response(report, repo.public_id)
        if report.assigned_reviewer_user_id == reviewer.user_id:
            return report_response(report, repo.public_id)
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This report is already assigned to another HR reviewer")
    if report.status in {"approved", "rejected"}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Generate a new report version before submitting after a final decision")
    report.status = "submitted"
    report.submitted_at = utc_now()
    report.assigned_reviewer_user_id = reviewer.user_id
    report.reviewed_by_user_id = None
    report.review_comment = None
    report.reviewed_at = None
    add_audit_event(
        db,
        action="report.submit",
        outcome="success",
        actor_user=current_user,
        resource_type="report",
        resource_id=str(report.report_id),
        metadata={"repository_id": str(repo.public_id), "reviewer_id": str(reviewer.public_id)},
    )
    db.commit()
    db.refresh(report)
    return report_response(report, repo.public_id)
