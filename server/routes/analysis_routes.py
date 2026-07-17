from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AnalysisResult, GitHubData, Repository, User
from services.auth_service import get_current_user

router = APIRouter()


class StartAnalysisResponse(BaseModel):
    analysis_id: int
    final_score: float
    risk_level: str

    class Config:
        schema_extra = {
            "example": {
                "analysis_id": 12,
                "final_score": 81.67,
                "risk_level": "Low"
            }
        }


class AnalysisResultResponse(BaseModel):
    analysis_id: int
    repository_id: int
    contribution_score: Optional[float]
    code_quality_score: Optional[float]
    security_score: Optional[float]
    final_score: Optional[float]
    risk_level: Optional[str]
    analyzed_date: Optional[datetime]

    class Config:
        schema_extra = {
            "example": {
                "analysis_id": 12,
                "repository_id": 4,
                "contribution_score": 80.0,
                "code_quality_score": 75.0,
                "security_score": 90.0,
                "final_score": 81.67,
                "risk_level": "Low",
                "analyzed_date": "2026-07-16T20:00:00Z"
            }
        }


def get_repository(repository_id: int, db: Session) -> Repository:
    repo = db.query(Repository).filter(Repository.repository_id == repository_id).first()
    if not repo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    return repo


@router.post("/{repository_id}/start", response_model=StartAnalysisResponse)
def start_analysis(repository_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    repo = get_repository(repository_id, db)
    if repo.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    github_data = db.query(GitHubData).filter(GitHubData.repository_id == repository_id).first()
    if not github_data:
        github_data = GitHubData(repository_id=repository_id)
        db.add(github_data)
        db.commit()
        db.refresh(github_data)

    existing = db.query(AnalysisResult).filter(AnalysisResult.repository_id == repository_id).first()
    if existing:
        return {"message": "Analysis already completed", "analysis_id": existing.analysis_id}

    contribution_score = min(100.0, github_data.total_commits * 2.0)
    code_quality_score = 75.0 if github_data.readme_content else 60.0
    security_score = 90.0
    final_score = round((contribution_score + code_quality_score + security_score) / 3.0, 2)

    analysis = AnalysisResult(
        repository_id=repository_id,
        contribution_score=contribution_score,
        code_quality_score=code_quality_score,
        security_score=security_score,
        final_score=final_score,
        risk_level="Low" if final_score >= 75 else "Medium",
    )

    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return {"analysis_id": analysis.analysis_id, "final_score": analysis.final_score, "risk_level": analysis.risk_level}


@router.get("/{repository_id}/result", response_model=AnalysisResultResponse)
def get_analysis_result(repository_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    repo = get_repository(repository_id, db)
    if repo.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    analysis = db.query(AnalysisResult).filter(AnalysisResult.repository_id == repository_id).first()
    if not analysis:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis results not found")
    return {
        "analysis_id": analysis.analysis_id,
        "repository_id": analysis.repository_id,
        "contribution_score": float(analysis.contribution_score) if analysis.contribution_score is not None else None,
        "code_quality_score": float(analysis.code_quality_score) if analysis.code_quality_score is not None else None,
        "security_score": float(analysis.security_score) if analysis.security_score is not None else None,
        "final_score": float(analysis.final_score) if analysis.final_score is not None else None,
        "risk_level": analysis.risk_level,
        "analyzed_date": analysis.analyzed_date,
    }
