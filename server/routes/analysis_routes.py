from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AnalysisResult, Finding, GitHubData, User
from services.auth_service import get_current_user
from services.authorization_service import get_authorized_repository
from services.contribution_service import evaluate_contribution

router = APIRouter()


def finding_response(finding: Finding) -> dict[str, str | int | None]:
    return {
        "finding_id": finding.finding_id,
        "category": finding.category,
        "severity": finding.severity,
        "title": finding.title,
        "description": finding.description,
        "recommendation": finding.recommendation,
    }


def analysis_response(
    analysis: AnalysisResult,
    repository_id: UUID,
    *,
    contribution: dict | None = None,
) -> dict:
    response = {
        "analysis_id": analysis.analysis_id,
        "repository_id": repository_id,
        "contribution_score": (
            float(analysis.contribution_score)
            if analysis.contribution_score is not None
            else None
        ),
        "code_quality_score": (
            float(analysis.code_quality_score)
            if analysis.code_quality_score is not None
            else None
        ),
        "security_score": (
            float(analysis.security_score)
            if analysis.security_score is not None
            else None
        ),
        "final_score": (
            float(analysis.final_score) if analysis.final_score is not None else None
        ),
        "risk_level": analysis.risk_level,
        "analyzed_date": analysis.analyzed_date,
        "findings": [
            finding_response(finding)
            for finding in sorted(
                analysis.findings,
                key=lambda item: item.finding_id,
            )
        ],
    }
    if contribution is not None:
        response["contribution"] = contribution
    return response


@router.post("/{repository_id}/start")
def start_analysis(
    repository_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    repo = get_authorized_repository(repository_id, current_user, db)

    snapshot = repo.latest_snapshot
    github_data = None
    if snapshot is None:
        github_data = (
            db.query(GitHubData)
            .filter(GitHubData.repository_id == repo.repository_id)
            .first()
        )
    if snapshot is None and github_data is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="GitHub data not found",
        )

    existing = (
        db.query(AnalysisResult)
        .filter(AnalysisResult.repository_id == repo.repository_id)
        .first()
    )
    if existing:
        return analysis_response(existing, repo.public_id)

    evidence = snapshot or github_data
    contribution = evaluate_contribution(evidence)
    contribution_score = contribution["score"]
    readme_present = bool(
        snapshot.readme_text if snapshot is not None else github_data.readme_content
    )
    # Code-quality and security scores remain their existing temporary values
    # until their dedicated analysers replace them in later stages.
    code_quality_score = 75.0 if readme_present else 60.0
    security_score = 90.0
    final_score = round(
        (contribution_score + code_quality_score + security_score) / 3.0,
        2,
    )

    analysis = AnalysisResult(
        repository_id=repo.repository_id,
        contribution_score=contribution_score,
        code_quality_score=code_quality_score,
        security_score=security_score,
        final_score=final_score,
        risk_level="Low" if final_score >= 75 else "Medium",
    )
    db.add(analysis)
    db.flush()

    for item in contribution["findings"]:
        db.add(
            Finding(
                analysis_id=analysis.analysis_id,
                category="contribution",
                severity=item["severity"],
                title=item["title"],
                description=item["description"],
                recommendation=item["recommendation"],
            )
        )

    db.commit()
    db.refresh(analysis)
    return analysis_response(
        analysis,
        repo.public_id,
        contribution=contribution,
    )


@router.get("/{repository_id}/result")
def get_analysis_result(
    repository_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    repo = get_authorized_repository(repository_id, current_user, db)
    analysis = (
        db.query(AnalysisResult)
        .filter(AnalysisResult.repository_id == repo.repository_id)
        .first()
    )
    if not analysis:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Analysis results not found",
        )
    return analysis_response(analysis, repo.public_id)
