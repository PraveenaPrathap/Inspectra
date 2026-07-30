from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Job, Repository, User
from app.schemas import JobResponse
from routes.github_routes import job_response
from services.auth_service import get_current_user
from services.authorization_service import get_authorized_repository


router = APIRouter()


@router.get("/{job_id}", response_model=JobResponse)
def get_job(
    job_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(Job).filter(Job.id == job_id).first()
    if job is None or job.repository_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    repository = (
        db.query(Repository)
        .filter(Repository.repository_id == job.repository_id)
        .first()
    )
    if repository is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    get_authorized_repository(repository.public_id, current_user, db)
    return job_response(job, repository.public_id)
