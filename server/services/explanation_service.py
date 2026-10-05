"""Advisory comparison of a project explanation with stored evidence."""

from __future__ import annotations

import re
from typing import Any


STOP_WORDS = {"a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "i", "in", "is", "it", "my", "of", "on", "or", "project", "system", "that", "the", "this", "to", "uses", "using", "with"}
UNVERIFIABLE_TERMS = {"best", "complete", "fast", "high quality", "perfect", "scalable", "secure", "robust"}


def _value(source: Any, name: str, default: Any) -> Any:
    return source.get(name, default) if isinstance(source, dict) else getattr(source, name, default)


def _statements(explanation: str) -> list[str]:
    return [item.strip() for item in re.split(r"(?:[.!?]+|\n)+", explanation) if item.strip()]


def compare_explanation(explanation: str, snapshot: Any) -> dict[str, Any]:
    """Classify statements using only collected snapshot evidence."""
    metadata = _value(snapshot, "github_metadata", {}) or {}
    paths = [str(item.get("path") or "") for item in ((_value(snapshot, "file_tree", {}) or {}).get("entries", [])) if isinstance(item, dict)]
    corpus = " ".join([
        str(_value(snapshot, "readme_text", "") or ""),
        str(metadata.get("description", "")),
        " ".join(paths),
        " ".join(str(name) for name in (_value(snapshot, "languages", {}) or {}).keys()),
        " ".join(str(item.get("message", "")) for item in (_value(snapshot, "commits", []) or []) if isinstance(item, dict)),
    ]).lower()
    results = []
    for statement in _statements(explanation):
        lower = statement.lower()
        keywords = [word for word in re.findall(r"[a-zA-Z][a-zA-Z0-9+#.-]{2,}", lower) if word not in STOP_WORDS]
        matches = [word for word in keywords if word in corpus]
        if any(term in lower for term in UNVERIFIABLE_TERMS):
            status = "cannot_verify"
            evidence = "The statement is a quality or capability claim that repository evidence alone cannot prove."
        elif len(matches) >= 2 or (keywords and len(matches) == len(keywords)):
            status = "supported"
            evidence = "Matching terms were found in the README, repository structure, languages, metadata, or commit evidence: " + ", ".join(matches[:5]) + "."
        elif matches:
            status = "partially_supported"
            evidence = "Some terms were found in stored repository evidence: " + ", ".join(matches[:5]) + "."
        else:
            status = "unsupported"
            evidence = "No matching repository evidence was found for the specific terms in this statement."
        results.append({"statement": statement, "status": status, "evidence": evidence})
    return {
        "results": results,
        "limitations": [
            "This is an advisory keyword-and-evidence comparison, not proof of authorship, honesty, or implementation completeness.",
            "Only the selected immutable repository snapshot was considered.",
        ],
    }
