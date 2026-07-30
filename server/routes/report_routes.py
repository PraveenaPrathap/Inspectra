from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Report, User
from services.auth_service import get_current_user
from services.authorization_service import get_authorized_repository

router = APIRouter()


@router.get("/{repository_id}")
def get_report(repository_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    repo = get_authorized_repository(repository_id, current_user, db)

    report = db.query(Report).filter(Report.repository_id == repo.repository_id).first()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    return {
        "report_id": report.report_id,
        "repository_id": repo.public_id,
        "report_title": report.report_title,
        "summary": report.summary,
        "generated_date": report.generated_date,
    }
