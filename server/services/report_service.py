"""Build a portable, evidence-bound project report."""

from __future__ import annotations

from typing import Any


def _score(value: Any) -> float | None:
    return float(value) if value is not None else None


def build_report_content(repository: Any, analysis: Any, snapshot: Any, comparison: Any | None) -> dict[str, Any]:
    """Create report sections only from persisted analysis and snapshot data."""
    findings = sorted(analysis.findings, key=lambda item: (item.severity or "", item.finding_id))
    recommendations = list(dict.fromkeys(
        item.recommendation for item in findings if item.recommendation
    ))
    limitations = [
        "Scores are evidence-based indicators, not conclusive authorship or security judgments.",
        "This report is tied to one immutable repository snapshot and can become outdated after a new commit.",
    ]
    if comparison:
        limitations.extend(comparison.limitations or [])
    return {
        "evidence": {
            "repository_url": repository.repository_url,
            "repository_name": repository.repository_name,
            "owner_name": repository.owner_name,
            "default_branch": snapshot.default_branch if snapshot else repository.default_branch,
            "commit_sha": snapshot.commit_sha if snapshot else None,
            "collected_at": snapshot.collected_at.isoformat() if snapshot and snapshot.collected_at else None,
        },
        "scores": {
            "final": _score(analysis.final_score),
            "contribution": _score(analysis.contribution_score),
            "code_quality": _score(analysis.code_quality_score),
            "security": _score(analysis.security_score),
            "risk_level": analysis.risk_level,
        },
        "findings": [
            {
                "category": item.category,
                "severity": item.severity,
                "title": item.title,
                "description": item.description,
                "recommendation": item.recommendation,
            }
            for item in findings
        ],
        "recommendations": recommendations,
        "explanation_comparison": (
            {
                "explanation": comparison.explanation_text,
                "results": comparison.results,
                "limitations": comparison.limitations,
            }
            if comparison else None
        ),
        "limitations": list(dict.fromkeys(limitations)),
    }


def build_report_summary(content: dict[str, Any]) -> str:
    scores = content["scores"]
    finding_count = len(content["findings"])
    return (
        f"Evidence-bound report for commit {content['evidence']['commit_sha'] or 'unavailable'}, "
        f"with a final score of {scores['final'] if scores['final'] is not None else 'unavailable'}/100 "
        f"and {finding_count} recorded finding{'s' if finding_count != 1 else ''}."
    )
