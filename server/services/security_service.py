"""Basic, explainable security checks for bounded repository evidence."""

from __future__ import annotations

import re
from pathlib import PurePosixPath
from typing import Any


SENSITIVE_FILE_NAMES = {".env", ".env.local", ".env.production", "credentials.json", "secrets.yml", "secrets.yaml"}
PRIVATE_KEY_SUFFIXES = {".pem", ".key", ".p12", ".pfx"}
DEPENDENCY_FILES = {"package.json", "package-lock.json", "requirements.txt", "pyproject.toml", "poetry.lock", "pom.xml", "build.gradle", "composer.json", "cargo.toml", "go.mod"}
WILDCARD_CORS = re.compile(
    r"(?:allow_origins\s*=\s*\[\s*[\"']\*[\"']|access-control-allow-origin\s*[:=]\s*[\"']?\*)",
    re.IGNORECASE,
)
DEBUG_ENABLED = re.compile(r"(?:\bdebug\s*=\s*true\b|\bdebug\s*:\s*true\b)", re.IGNORECASE)
INSECURE_HTTP = re.compile(r"http://(?!localhost\b|127\.0\.0\.1\b|0\.0\.0\.0\b)[^\s\"'<>]+", re.IGNORECASE)
PRIVATE_KEY_HEADER = re.compile(r"-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----")


def _value(source: Any, name: str, default: Any) -> Any:
    if isinstance(source, dict):
        return source.get(name, default)
    return getattr(source, name, default)


def _entries(source: Any) -> list[dict[str, Any]]:
    tree = _value(source, "file_tree", {})
    values = tree.get("entries", []) if isinstance(tree, dict) else tree
    return [item for item in values if isinstance(item, dict)] if isinstance(values, list) else []


def _source_files(source: Any) -> list[dict[str, str]]:
    values = _value(source, "source_files", [])
    if not isinstance(values, list):
        return []
    return [
        item for item in values
        if isinstance(item, dict)
        and isinstance(item.get("path"), str)
        and isinstance(item.get("content"), str)
    ]


def _locations(locations: list[str]) -> str:
    visible = locations[:5]
    suffix = "" if len(locations) <= len(visible) else f" and {len(locations) - len(visible)} more"
    return ", ".join(visible) + suffix


def evaluate_security(github_data: Any) -> dict[str, Any]:
    """Detect basic risks without exposing or returning secret values."""

    entries = _entries(github_data)
    paths = [str(item.get("path") or "") for item in entries if item.get("type", "blob") == "blob"]
    path_objects = [PurePosixPath(path) for path in paths if path]
    source_files = _source_files(github_data)

    sensitive_files = [
        path.as_posix()
        for path in path_objects
        if path.name.lower() in SENSITIVE_FILE_NAMES
    ]
    private_key_files = [
        path.as_posix()
        for path in path_objects
        if path.suffix.lower() in PRIVATE_KEY_SUFFIXES or path.name.lower() in {"id_rsa", "id_ed25519"}
    ]
    dependency_files = [path.as_posix() for path in path_objects if path.name.lower() in DEPENDENCY_FILES]
    workflow_files = [
        path.as_posix()
        for path in path_objects
        if path.as_posix().lower().startswith(".github/workflows/")
    ]

    credential_markers: list[str] = []
    private_key_markers: list[str] = []
    wildcard_cors: list[str] = []
    debug_enabled: list[str] = []
    insecure_http: list[str] = []
    for source_file in source_files:
        path = source_file["path"]
        for line_number, line in enumerate(source_file["content"].splitlines(), start=1):
            location = f"{path}:{line_number}"
            if "<redacted-sensitive-value>" in line:
                credential_markers.append(location)
            if PRIVATE_KEY_HEADER.search(line) or "<redacted-private-key>" in line:
                private_key_markers.append(location)
            if WILDCARD_CORS.search(line):
                wildcard_cors.append(location)
            if DEBUG_ENABLED.search(line):
                debug_enabled.append(location)
            if INSECURE_HTTP.search(line):
                insecure_http.append(location)

    findings: list[dict[str, str]] = []
    if private_key_files or private_key_markers:
        locations = private_key_files + private_key_markers
        findings.append({
            "severity": "critical",
            "title": "Possible private-key material detected",
            "description": f"Private-key file names or headers were found at {_locations(locations)}. Key values are not exposed by Inspectra.",
            "recommendation": "Remove private keys from the repository, revoke exposed credentials, and store secrets in an approved secret manager.",
        })
    if sensitive_files:
        findings.append({
            "severity": "high",
            "title": "Sensitive configuration file detected",
            "description": f"Potentially sensitive configuration files were found at {_locations(sensitive_files)}.",
            "recommendation": "Do not commit real credentials. Use environment variables, secret management, and a safe example file instead.",
        })
    if credential_markers:
        findings.append({
            "severity": "high",
            "title": "Possible hard-coded credential detected",
            "description": f"Secret-like assignment values were detected at {_locations(credential_markers)}. Values are masked and never returned in this finding.",
            "recommendation": "Rotate the credential if it is real, remove it from source control, and load it from a secret manager or environment variable.",
        })
    if wildcard_cors:
        findings.append({
            "severity": "medium",
            "title": "Wildcard CORS configuration detected",
            "description": f"Wildcard cross-origin access was found at {_locations(wildcard_cors)}.",
            "recommendation": "Restrict allowed origins to the trusted frontend domains in production.",
        })
    if debug_enabled:
        findings.append({
            "severity": "medium",
            "title": "Debug mode may be enabled",
            "description": f"A debug-enabled configuration pattern was found at {_locations(debug_enabled)}.",
            "recommendation": "Ensure debug mode is disabled in production deployments.",
        })
    if insecure_http:
        findings.append({
            "severity": "low",
            "title": "Non-local HTTP URL detected",
            "description": f"Non-local HTTP URLs were found at {_locations(insecure_http)}.",
            "recommendation": "Use HTTPS for external services unless an explicitly documented exception applies.",
        })

    deductions = {"critical": 50, "high": 25, "medium": 10, "low": 3}
    score = 100.0
    for item in findings:
        score -= deductions[item["severity"]]
    score = max(0.0, round(score, 2))

    coverage = _value(github_data, "coverage", {})
    coverage = coverage if isinstance(coverage, dict) else {}
    limitations = [
        "This is a basic pattern and file-name scan; it does not replace a professional security review or dependency vulnerability database."
    ]
    if not source_files:
        limitations.append("No selected source-file contents were available for content-pattern checks.")
    if workflow_files:
        limitations.append("Workflow files were identified, but workflow content scanning is not implemented yet.")
    if coverage.get("tree_truncated"):
        limitations.append("The GitHub file tree was truncated, so some paths may not have been assessed.")

    return {
        "score": score,
        "label": "critical" if score < 40 else "high" if score < 60 else "medium" if score < 80 else "low",
        "metrics": {
            "files_checked": len(paths),
            "source_files_scanned": len(source_files),
            "sensitive_files": len(sensitive_files),
            "private_key_indicators": len(private_key_files) + len(private_key_markers),
            "credential_indicators": len(credential_markers),
            "wildcard_cors_indicators": len(wildcard_cors),
            "debug_indicators": len(debug_enabled),
            "insecure_http_indicators": len(insecure_http),
            "dependency_files": dependency_files,
            "workflow_files": workflow_files,
        },
        "findings": findings,
        "limitations": limitations,
    }
