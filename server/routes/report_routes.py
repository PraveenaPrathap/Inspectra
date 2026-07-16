from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Report, Repository, User
from services.auth_service import get_current_user

router = APIRouter()


class ReportResponse(BaseModel):
    report_id: int
    repository_id: int
    report_title: Optional[str]
    summary: Optional[str]
    generated_date: Optional[str]

    class Config:
        schema_extra = {
            "example": {
                "report_id": 7,
                "repository_id": 4,
                "report_title": "Inspectra Repository Report",
                "summary": "The repository is healthy with a low security risk.",
                "generated_date": "2026-07-16T20:00:00Z"
            }
        }



def get_repository(repository_id: int, db: Session) -> Repository:
    repo = db.query(Repository).filter(Repository.repository_id == repository_id).first()
    if not repo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    return repo


@router.get("/{repository_id}", response_model=ReportResponse)
def get_report(repository_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    repo = get_repository(repository_id, db)
    if repo.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    report = db.query(Report).filter(Report.repository_id == repository_id).first()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    return {
        "report_id": report.report_id,
        "repository_id": report.repository_id,
        "report_title": report.report_title,
        "summary": report.summary,
        "generated_date": report.generated_date,
    }
