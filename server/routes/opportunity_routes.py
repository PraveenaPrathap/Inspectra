"""Public opportunities, candidate applications, and recruiter decisions."""

import base64
import binascii
import mimetypes
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ApplicationRepository, JobApplication, Notification, RecruitmentJob, Repository, User
from app.schemas import ApplicationDecisionRequest, CVUploadRequest, JobApplicationRequest, RecruitmentJobRequest
from services.auth_service import add_audit_event, get_current_user
from services.authorization_service import require_roles

router = APIRouter()
CV_STORAGE_DIR = Path(__file__).resolve().parent.parent / "storage" / "candidate_cvs"
MAX_CV_BYTES = 5 * 1024 * 1024
ALLOWED_CV_EXTENSIONS = {".pdf", ".doc", ".docx"}


def job_response(job: RecruitmentJob) -> dict:
    return {"job_id": str(job.id), "title": job.title, "company_name": job.company_name, "location": job.location, "description": job.description, "status": job.status, "posted_by": job.hr_user.name, "created_at": job.created_at}


def application_response(application: JobApplication) -> dict:
    return {"application_id": str(application.id), "job": job_response(application.job), "applicant": {"user_id": str(application.applicant.public_id), "name": application.applicant.name, "email": application.applicant.email}, "cv_url": application.cv_url, "portfolio_url": application.portfolio_url, "cover_note": application.cover_note, "status": application.status, "reviewer_note": application.reviewer_note, "reviewed_at": application.reviewed_at, "created_at": application.created_at, "repositories": [{"repository_id": str(item.repository.public_id), "name": f"{item.repository.owner_name}/{item.repository.repository_name}", "url": item.repository.repository_url, "status": item.repository.status} for item in application.repositories]}


@router.get("")
def list_open_opportunities(db: Session = Depends(get_db)):
    jobs = db.query(RecruitmentJob).filter(RecruitmentJob.status == "open").order_by(RecruitmentJob.created_at.desc()).all()
    return {"items": [job_response(job) for job in jobs]}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_opportunity(payload: RecruitmentJobRequest, current_user: User = Depends(require_roles("reviewer")), db: Session = Depends(get_db)):
    job = RecruitmentJob(hr_user_id=current_user.user_id, **payload.model_dump())
    db.add(job); db.flush()
    add_audit_event(db, action="opportunity.create", outcome="success", actor_user=current_user, resource_type="opportunity", resource_id=str(job.id))
    db.commit(); db.refresh(job)
    return job_response(job)


@router.get("/mine")
def my_opportunities(current_user: User = Depends(require_roles("reviewer")), db: Session = Depends(get_db)):
    jobs = db.query(RecruitmentJob).filter(RecruitmentJob.hr_user_id == current_user.user_id).order_by(RecruitmentJob.created_at.desc()).all()
    return {"items": [job_response(job) for job in jobs]}


@router.post("/cv-upload", status_code=status.HTTP_201_CREATED)
def upload_cv(payload: CVUploadRequest, current_user: User = Depends(require_roles("developer"))):
    """Store a candidate CV locally and return its protected reference."""
    suffix = Path(payload.file_name).suffix.lower()
    if suffix not in ALLOWED_CV_EXTENSIONS:
        raise HTTPException(status_code=422, detail="Upload a PDF, DOC, or DOCX CV file")
    try:
        content = base64.b64decode(payload.content_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(status_code=422, detail="The selected CV file could not be read") from exc
    if not content or len(content) > MAX_CV_BYTES:
        raise HTTPException(status_code=422, detail="CV files must be between 1 byte and 5 MB")

    file_id = uuid4()
    CV_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    (CV_STORAGE_DIR / f"{file_id}{suffix}").write_bytes(content)
    return {"cv_url": f"cv-file:{file_id}", "file_name": Path(payload.file_name).name}


@router.get("/cv/{file_id}")
def download_cv(file_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Let the applicant or the recruiter who owns the vacancy retrieve a CV."""
    reference = f"cv-file:{file_id}"
    application = db.query(JobApplication).filter(JobApplication.cv_url == reference).first()
    if not application:
        raise HTTPException(status_code=404, detail="CV file not found")
    can_view = (
        (current_user.role == "developer" and application.applicant_user_id == current_user.user_id)
        or (current_user.role == "reviewer" and application.job.hr_user_id == current_user.user_id)
        or current_user.role == "administrator"
    )
    if not can_view:
        raise HTTPException(status_code=403, detail="You do not have access to this CV")
    file_path = next(CV_STORAGE_DIR.glob(f"{file_id}.*"), None)
    if not file_path or not file_path.is_file():
        raise HTTPException(status_code=404, detail="CV file not found")
    media_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    return FileResponse(file_path, media_type=media_type, filename=f"candidate-cv{file_path.suffix}")


@router.post("/{job_id}/apply", status_code=status.HTTP_201_CREATED)
def apply_to_opportunity(job_id: UUID, payload: JobApplicationRequest, current_user: User = Depends(require_roles("developer")), db: Session = Depends(get_db)):
    job = db.query(RecruitmentJob).filter(RecruitmentJob.id == job_id, RecruitmentJob.status == "open").first()
    if not job:
        raise HTTPException(status_code=404, detail="Open opportunity not found")
    repositories = db.query(Repository).filter(Repository.public_id.in_(payload.repository_ids), Repository.user_id == current_user.user_id, Repository.deleted_at.is_(None)).all()
    if len(repositories) != len(set(payload.repository_ids)):
        raise HTTPException(status_code=422, detail="Select one or more of your own active repositories")
    # Check first, so a repeat click receives a useful message instead of a
    # database uniqueness error becoming an HTTP 500 response.
    already_applied = db.query(JobApplication.id).filter(
        JobApplication.job_id == job.id,
        JobApplication.applicant_user_id == current_user.user_id,
    ).first()
    if already_applied:
        raise HTTPException(status_code=409, detail="You have already applied for this opportunity")

    application = JobApplication(job_id=job.id, applicant_user_id=current_user.user_id, cv_url=payload.cv_url.strip(), portfolio_url=payload.portfolio_url.strip() if payload.portfolio_url else None, cover_note=payload.cover_note.strip() if payload.cover_note else None)
    try:
        db.add(application)
        db.flush()
        for repository in repositories:
            db.add(ApplicationRepository(application_id=application.id, repository_id=repository.repository_id))
        db.add(Notification(user_id=job.hr_user_id, notification_type="application_received", title="New opportunity application", message=f"{current_user.name} applied for {job.title}.", link="/recruiter"))
        add_audit_event(db, action="opportunity.apply", outcome="success", actor_user=current_user, resource_type="application", resource_id=str(application.id), metadata={"job_id": str(job.id)})
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="You have already applied for this opportunity") from exc
    db.refresh(application)
    return application_response(application)


@router.get("/applications/mine")
def my_applications(current_user: User = Depends(require_roles("developer")), db: Session = Depends(get_db)):
    applications = db.query(JobApplication).filter(JobApplication.applicant_user_id == current_user.user_id).order_by(JobApplication.created_at.desc()).all()
    return {"items": [application_response(item) for item in applications]}


@router.get("/applications")
def recruiter_applications(current_user: User = Depends(require_roles("reviewer")), db: Session = Depends(get_db)):
    """List every candidate who applied to an opportunity owned by this recruiter."""
    applications = (
        db.query(JobApplication)
        .join(RecruitmentJob)
        .filter(RecruitmentJob.hr_user_id == current_user.user_id)
        .order_by(JobApplication.created_at.desc())
        .all()
    )
    return {"items": [application_response(item) for item in applications]}


@router.get("/applications/{application_id}/repositories")
def application_repositories(application_id: UUID, current_user: User = Depends(require_roles("reviewer")), db: Session = Depends(get_db)):
    """Return only the repositories deliberately attached to one candidate application."""
    application = (
        db.query(JobApplication)
        .join(RecruitmentJob)
        .filter(JobApplication.id == application_id, RecruitmentJob.hr_user_id == current_user.user_id)
        .first()
    )
    if not application:
        raise HTTPException(status_code=404, detail="Candidate application not found")
    return {"items": [{
        "repository_id": str(item.repository.public_id),
        "owner_name": item.repository.owner_name,
        "repository_name": item.repository.repository_name,
        "status": item.repository.status,
    } for item in application.repositories]}


@router.get("/{job_id}/applications")
def job_applications(job_id: UUID, current_user: User = Depends(require_roles("reviewer")), db: Session = Depends(get_db)):
    job = db.query(RecruitmentJob).filter(RecruitmentJob.id == job_id, RecruitmentJob.hr_user_id == current_user.user_id).first()
    if not job: raise HTTPException(status_code=404, detail="Opportunity not found")
    return {"items": [application_response(item) for item in job.applications]}


@router.post("/applications/{application_id}/decision")
def decide_application(application_id: UUID, payload: ApplicationDecisionRequest, current_user: User = Depends(require_roles("reviewer")), db: Session = Depends(get_db)):
    application = db.query(JobApplication).join(RecruitmentJob).filter(JobApplication.id == application_id, RecruitmentJob.hr_user_id == current_user.user_id).first()
    if not application: raise HTTPException(status_code=404, detail="Application not found")
    application.status = payload.decision; application.reviewer_note = payload.reviewer_note.strip() or None; application.reviewed_at = datetime.now(timezone.utc)
    title = "Interview invitation" if payload.decision == "interview_invited" else "Application update"
    message = f"You have been invited to interview for {application.job.title}." if payload.decision == "interview_invited" else f"Your application for {application.job.title} was not selected at this time."
    db.add(Notification(user_id=application.applicant_user_id, notification_type=payload.decision, title=title, message=message, link="/opportunities"))
    add_audit_event(db, action="opportunity.decision", outcome="success", actor_user=current_user, resource_type="application", resource_id=str(application.id), metadata={"decision": payload.decision})
    db.commit(); db.refresh(application)
    return application_response(application)
