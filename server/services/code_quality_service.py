from __future__ import annotations

from typing import Any, Dict


def evaluate_code_quality(github_data: Any) -> Dict[str, Any]:
    readme_present = bool(getattr(github_data, "readme_content", None))
    file_count = len(getattr(github_data, "file_tree", []) or [])
    branch_count = getattr(github_data, "total_branches", 0) or 0

    score = 60.0
    if readme_present:
        score += 10.0
    if file_count >= 5:
        score += 10.0
    if branch_count >= 2:
        score += 10.0

    score = min(100.0, round(score, 2))
    label = "excellent" if score >= 85 else "good" if score >= 70 else "needs-improvement"
    return {"score": score, "label": label}
