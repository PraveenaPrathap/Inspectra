from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AnalysisResult, ExplanationComparison, Finding, GitHubData, User
from app.schemas import ExplanationComparisonRequest
from services.auth_service import get_current_user
from services.authorization_service import get_authorized_repository
from services.ai_insight_service import (
    AIInsightGenerationError,
    AIInsightUnavailableError,
    build_evidence_context,
    generate_ai_insight,
)
from services.code_quality_service import evaluate_code_quality
from services.contribution_service import evaluate_contribution
from services.explanation_service import compare_explanation
from services.osv_service import evaluate_osv_vulnerabilities
from services.scoring_service import calculate_final_score
from services.security_service import evaluate_security

router = APIRouter()


def comparison_response(comparison: ExplanationComparison, repository_id: UUID, commit_sha: str | None) -> dict:
    return {"comparison_id": comparison.comparison_id, "repository_id": repository_id, "snapshot_id": str(comparison.snapshot_id), "commit_sha": commit_sha, "explanation": comparison.explanation_text, "results": comparison.results, "limitations": comparison.limitations, "created_at": comparison.created_at}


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
    code_quality: dict | None = None,
    security: dict | None = None,
    scoring: dict | None = None,
) -> dict:
    response = {
        "analysis_id": analysis.analysis_id,
        "repository_id": repository_id,
        "snapshot_id": str(analysis.snapshot_id) if analysis.snapshot_id else None,
        "commit_sha": analysis.snapshot.commit_sha if analysis.snapshot else None,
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
    if code_quality is not None:
        response["code_quality"] = code_quality
    if security is not None:
        response["security"] = security
    if scoring is not None:
        response["scoring"] = scoring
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
        .filter(
            AnalysisResult.repository_id == repo.repository_id,
            AnalysisResult.snapshot_id == (snapshot.id if snapshot else None),
        )
        .first()
    )
    if existing:
        return analysis_response(existing, repo.public_id)

    evidence = snapshot or github_data
    contribution = evaluate_contribution(evidence)
    contribution_score = contribution["score"]
    code_quality = evaluate_code_quality(evidence)
    code_quality_score = code_quality["score"]
    security = evaluate_security(evidence)
    osv = evaluate_osv_vulnerabilities(evidence)
    security["findings"].extend(osv["findings"])
    security["limitations"].extend(osv["limitations"])
    security["metrics"]["osv_dependencies_checked"] = osv["metrics"]["dependencies_checked"]
    security["metrics"]["osv_vulnerabilities"] = osv["metrics"]["vulnerabilities"]
    security["score"] = max(0.0, security["score"] - min(50.0, len(osv["findings"]) * 25.0))
    security["label"] = (
        "critical" if security["score"] < 40 else "high" if security["score"] < 60 else "medium" if security["score"] < 80 else "low"
    )
    security_score = security["score"]
    scoring = calculate_final_score(
        contribution_score,
        code_quality_score,
        security_score,
        security["findings"],
    )

    analysis = AnalysisResult(
        repository_id=repo.repository_id,
        snapshot_id=snapshot.id if snapshot else None,
        contribution_score=contribution_score,
        code_quality_score=code_quality_score,
        security_score=security_score,
        final_score=scoring["final_score"],
        risk_level=scoring["risk_level"],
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
    for item in code_quality["findings"]:
        db.add(
            Finding(
                analysis_id=analysis.analysis_id,
                category="code_quality",
                severity=item["severity"],
                title=item["title"],
                description=item["description"],
                recommendation=item["recommendation"],
            )
        )
    for item in security["findings"]:
        db.add(
            Finding(
                analysis_id=analysis.analysis_id,
                category="security",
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
        code_quality=code_quality,
        security=security,
        scoring=scoring,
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
        .filter(
            AnalysisResult.repository_id == repo.repository_id,
            AnalysisResult.snapshot_id == (repo.latest_snapshot_id if repo.latest_snapshot_id else None),
        )
        .first()
    )
    if not analysis:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Analysis results not found",
        )
    return analysis_response(analysis, repo.public_id)


@router.post("/{repository_id}/ai-insight")
def generate_analysis_ai_insight(
    repository_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate an optional advisory explanation for an existing analysis.

    Scores and findings are already persisted before this endpoint is called;
    the AI response is deliberately unable to alter them.
    """
    repo = get_authorized_repository(repository_id, current_user, db)
    analysis = (
        db.query(AnalysisResult)
        .filter(
            AnalysisResult.repository_id == repo.repository_id,
            AnalysisResult.snapshot_id == (
                repo.latest_snapshot_id if repo.latest_snapshot_id else None
            ),
        )
        .first()
    )
    if not analysis:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Run repository analysis before generating an AI insight",
        )

    try:
        context = build_evidence_context(repo, analysis, repo.latest_snapshot)
        insight = generate_ai_insight(context)
    except AIInsightUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI insight is not configured. Check the server AI settings.",
        ) from exc
    except AIInsightGenerationError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        # A malformed legacy record must not crash the API proxy.
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI insight could not be prepared for this analysis. Run the analysis again and retry.",
        ) from exc

    return {
        "analysis_id": analysis.analysis_id,
        "repository_id": str(repo.public_id),
        "snapshot_id": str(analysis.snapshot_id) if analysis.snapshot_id else None,
        "insight": insight.as_dict(),
    }


@router.get("/{repository_id}/history")
def analysis_history(
    repository_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    repo = get_authorized_repository(repository_id, current_user, db)
    analyses = (
        db.query(AnalysisResult)
        .filter(AnalysisResult.repository_id == repo.repository_id)
        .order_by(AnalysisResult.analyzed_date.desc())
        .all()
    )
    return {"items": [analysis_response(analysis, repo.public_id) for analysis in analyses]}


@router.post("/{repository_id}/explanation")
def compare_project_explanation(
    repository_id: UUID,
    payload: ExplanationComparisonRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    repo = get_authorized_repository(repository_id, current_user, db)
    if repo.latest_snapshot is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Collect repository evidence before comparing an explanation")
    comparison_data = compare_explanation(payload.explanation, repo.latest_snapshot)
    comparison = ExplanationComparison(repository_id=repo.repository_id, snapshot_id=repo.latest_snapshot.id, explanation_text=payload.explanation, results=comparison_data["results"], limitations=comparison_data["limitations"])
    db.add(comparison)
    db.commit()
    db.refresh(comparison)
    return comparison_response(comparison, repo.public_id, repo.latest_snapshot.commit_sha)


@router.get("/{repository_id}/explanations")
def explanation_history(
    repository_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    repo = get_authorized_repository(repository_id, current_user, db)
    comparisons = db.query(ExplanationComparison).filter(ExplanationComparison.repository_id == repo.repository_id).order_by(ExplanationComparison.created_at.desc()).all()
    return {"items": [comparison_response(item, repo.public_id, item.snapshot.commit_sha if hasattr(item, "snapshot") and item.snapshot else None) for item in comparisons]}
