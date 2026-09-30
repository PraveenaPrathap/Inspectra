"""Central, explainable final-score and risk-level calculation."""

from __future__ import annotations

from typing import Any


CONTRIBUTION_WEIGHT = 0.30
CODE_QUALITY_WEIGHT = 0.40
SECURITY_WEIGHT = 0.30


def calculate_final_score(
    contribution_score: float,
    code_quality_score: float,
    security_score: float,
    security_findings: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Apply approved category weights and critical-security risk override."""

    contribution = max(0.0, min(100.0, float(contribution_score)))
    quality = max(0.0, min(100.0, float(code_quality_score)))
    security = max(0.0, min(100.0, float(security_score)))
    weighted = {
        "contribution": round(contribution * CONTRIBUTION_WEIGHT, 2),
        "code_quality": round(quality * CODE_QUALITY_WEIGHT, 2),
        "security": round(security * SECURITY_WEIGHT, 2),
    }
    final_score = round(sum(weighted.values()), 2)
    has_critical_security_finding = any(
        str(item.get("severity", "")).lower() == "critical"
        for item in (security_findings or [])
    )
    if has_critical_security_finding:
        risk_level = "Critical"
    elif final_score >= 80:
        risk_level = "Low"
    elif final_score >= 60:
        risk_level = "Medium"
    elif final_score >= 40:
        risk_level = "High"
    else:
        risk_level = "Critical"
    return {
        "final_score": final_score,
        "risk_level": risk_level,
        "weights": {
            "contribution": CONTRIBUTION_WEIGHT,
            "code_quality": CODE_QUALITY_WEIGHT,
            "security": SECURITY_WEIGHT,
        },
        "weighted_points": weighted,
        "critical_security_override": has_critical_security_finding,
    }
