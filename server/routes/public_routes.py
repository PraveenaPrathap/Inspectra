"""Public, non-persistent repository checks for landing-page visitors."""

from fastapi import APIRouter, HTTPException, status

from app.schemas import QuickCheckRequest
from services.code_quality_service import evaluate_code_quality
from services.contribution_service import evaluate_contribution
from services.github_client import GitHubClient, GitHubClientError, GitHubEmptyRepositoryError
from services.github_service import InvalidGitHubUrl, canonicalize_github_url
from services.scoring_service import calculate_final_score
from services.security_service import evaluate_security

router = APIRouter()


@router.post("/quick-check")
def quick_check(payload: QuickCheckRequest):
    """Analyse a public repository without creating an account or saving evidence."""
    try:
        reference = canonicalize_github_url(payload.github_url)
    except InvalidGitHubUrl as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    try:
        with GitHubClient() as client:
            evidence = client.collect_repository(reference.owner, reference.repository)
    except GitHubEmptyRepositoryError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except GitHubClientError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    contribution = evaluate_contribution(evidence)
    code_quality = evaluate_code_quality(evidence)
    security = evaluate_security(evidence)
    scoring = calculate_final_score(
        contribution["score"], code_quality["score"], security["score"], security["findings"]
    )
    findings = [
        {"category": category, **finding}
        for category, result in (("contribution", contribution), ("code_quality", code_quality), ("security", security))
        for finding in result["findings"]
    ]
    return {
        "repository": {
            "name": f"{evidence.owner}/{evidence.name}",
            "url": evidence.canonical_url,
            "commit_sha": evidence.commit_sha,
            "default_branch": evidence.default_branch,
            "collected_at": evidence.coverage["collected_at"],
        },
        "evidence": {
            "status": "ready",
            "visibility": evidence.visibility,
            "primary_language": evidence.primary_language,
            "collector": "GitHub REST API",
            "languages": evidence.languages,
            "coverage": evidence.coverage,
            "commits": evidence.commits,
            "contributors": evidence.contributors,
            "branches": evidence.branches,
            "pull_requests": evidence.pull_requests,
            "files": [
                {"path": entry.get("path"), "type": entry.get("type"), "size": entry.get("size")}
                for entry in evidence.file_tree["entries"][:200]
            ],
            "readme": evidence.readme_text,
        },
        "scores": {"contribution": contribution["score"], "code_quality": code_quality["score"], "security": security["score"], "final": scoring["final_score"], "risk_level": scoring["risk_level"]},
        "findings": findings,
        "limitations": contribution["limitations"] + code_quality["limitations"] + security["limitations"] + ["Quick Check results are not saved. Create an account to retain reports and application history."],
    }
