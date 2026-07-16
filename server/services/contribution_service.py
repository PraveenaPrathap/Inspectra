from __future__ import annotations

from typing import Any, Dict


def evaluate_contribution(github_data: Any) -> Dict[str, Any]:
    commits = getattr(github_data, "total_commits", 0) or 0
    contributors = getattr(github_data, "total_contributors", 0) or 0

    score = min(100.0, round(min(100.0, commits * 2.0) + contributors * 3.0, 2))
    level = "high" if score >= 80 else "medium" if score >= 60 else "low"
    return {"score": score, "level": level}
