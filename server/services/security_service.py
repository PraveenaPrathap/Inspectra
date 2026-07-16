from __future__ import annotations

from typing import Any, Dict


def evaluate_security(github_data: Any) -> Dict[str, Any]:
    readme_present = bool(getattr(github_data, "readme_content", None))
    contributors = getattr(github_data, "total_contributors", 0) or 0
    branches = getattr(github_data, "total_branches", 0) or 0
    files = len(getattr(github_data, "file_tree", []) or [])

    score = 70.0
    if readme_present:
        score += 10.0
    if contributors >= 2:
        score += 10.0
    if branches >= 2:
        score += 5.0
    if files >= 3:
        score += 5.0

    score = min(100.0, round(score, 2))
    return {"score": score, "label": "strong" if score >= 85 else "moderate" if score >= 70 else "needs-attention"}
