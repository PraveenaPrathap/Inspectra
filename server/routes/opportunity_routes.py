"""Public opportunities, candidate applications, and recruiter decisions."""

from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ApplicationRepository, JobApplication, Notification, RecruitmentJob, Repository, User
from app.schemas import ApplicationDecisionRequest, JobApplicationRequest, RecruitmentJobRequest
from services.auth_service import add_audit_event, get_current_user
from services.authorization_service import require_roles

router = APIRouter()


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


@router.post("/{job_id}/apply", status_code=status.HTTP_201_CREATED)
def apply_to_opportunity(job_id: UUID, payload: JobApplicationRequest, current_user: User = Depends(require_roles("developer")), db: Session = Depends(get_db)):
    job = db.query(RecruitmentJob).filter(RecruitmentJob.id == job_id, RecruitmentJob.status == "open").first()
    if not job:
        raise HTTPException(status_code=404, detail="Open opportunity not found")
    repositories = db.query(Repository).filter(Repository.public_id.in_(payload.repository_ids), Repository.user_id == current_user.user_id, Repository.deleted_at.is_(None)).all()
    if len(repositories) != len(set(payload.repository_ids)):
        raise HTTPException(status_code=422, detail="Select one or more of your own active repositories")
    application = JobApplication(job_id=job.id, applicant_user_id=current_user.user_id, cv_url=payload.cv_url.strip(), portfolio_url=payload.portfolio_url.strip() if payload.portfolio_url else None, cover_note=payload.cover_note.strip() if payload.cover_note else None)
    db.add(application); db.flush()
    for repository in repositories:
        db.add(ApplicationRepository(application_id=application.id, repository_id=repository.repository_id))
    db.add(Notification(user_id=job.hr_user_id, notification_type="application_received", title="New opportunity application", message=f"{current_user.name} applied for {job.title}.", link="/recruiter"))
    add_audit_event(db, action="opportunity.apply", outcome="success", actor_user=current_user, resource_type="application", resource_id=str(application.id), metadata={"job_id": str(job.id)})
    try: db.commit()
    except Exception as exc:
        db.rollback(); raise HTTPException(status_code=409, detail="You have already applied for this opportunity") from exc
    db.refresh(application)
    return application_response(application)


@router.get("/applications/mine")
def my_applications(current_user: User = Depends(require_roles("developer")), db: Session = Depends(get_db)):
    applications = db.query(JobApplication).filter(JobApplication.applicant_user_id == current_user.user_id).order_by(JobApplication.created_at.desc()).all()
    return {"items": [application_response(item) for item in applications]}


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
