"""Repository-structure and documentation quality checks.

The GitHub collector currently stores a file tree, not full source contents.
These checks therefore report only evidence they can support and clearly state
that complexity, duplication, and line-level checks are out of scope.
"""

from __future__ import annotations

from collections import Counter
from pathlib import PurePosixPath
import re
from typing import Any


SOURCE_EXTENSIONS = {
    ".py": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".java": "Java",
    ".cs": "C#",
    ".go": "Go",
    ".rb": "Ruby",
    ".php": "PHP",
    ".c": "C",
    ".h": "C/C++",
    ".cpp": "C++",
    ".cc": "C++",
    ".rs": "Rust",
    ".kt": "Kotlin",
    ".swift": "Swift",
}
DEPENDENCY_FILES = {
    "package.json",
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "requirements.txt",
    "pyproject.toml",
    "poetry.lock",
    "pom.xml",
    "build.gradle",
    "composer.json",
    "gemfile",
    "cargo.toml",
    "go.mod",
}


def _value(source: Any, name: str, default: Any) -> Any:
    if isinstance(source, dict):
        return source.get(name, default)
    return getattr(source, name, default)


def _tree_entries(source: Any) -> list[dict[str, Any]]:
    tree = _value(source, "file_tree", {})
    if isinstance(tree, dict):
        entries = tree.get("entries", [])
    else:
        entries = tree
    return [item for item in entries if isinstance(item, dict)] if isinstance(entries, list) else []


def _level(score: float) -> str:
    if score >= 80:
        return "excellent"
    if score >= 60:
        return "good"
    if score >= 40:
        return "needs-improvement"
    return "limited-evidence"


def _source_files(source: Any) -> list[dict[str, str]]:
    files = _value(source, "source_files", [])
    if not isinstance(files, list):
        return []
    return [
        item
        for item in files
        if isinstance(item, dict)
        and isinstance(item.get("path"), str)
        and isinstance(item.get("content"), str)
    ]


def _locations(locations: list[str]) -> str:
    visible = locations[:5]
    suffix = "" if len(locations) <= len(visible) else f" and {len(locations) - len(visible)} more"
    return ", ".join(visible) + suffix


def evaluate_code_quality(github_data: Any) -> dict[str, Any]:
    """Evaluate documentation and maintainability indicators from file evidence."""

    entries = _tree_entries(github_data)
    source_contents = _source_files(github_data)
    file_entries = [item for item in entries if item.get("type", "blob") == "blob"]
    paths = [str(item.get("path") or "") for item in file_entries]
    lowered_paths = [path.lower() for path in paths]
    path_objects = [PurePosixPath(path) for path in paths if path]

    source_files = [
        path for path in path_objects if path.suffix.lower() in SOURCE_EXTENSIONS
    ]
    language_counts = Counter(
        SOURCE_EXTENSIONS[path.suffix.lower()] for path in source_files
    )
    test_files = [
        path
        for path in path_objects
        if (
            "/test/" in f"/{path.as_posix().lower()}"
            or "/tests/" in f"/{path.as_posix().lower()}"
            or path.name.lower().startswith("test_")
            or path.name.lower().endswith(("_test.py", ".test.js", ".test.ts", ".spec.js", ".spec.ts", ".spec.tsx"))
        )
    ]
    readme = _value(github_data, "readme_text", None)
    if readme is None:
        readme = _value(github_data, "readme_content", None)
    readme_length = len(readme.strip()) if isinstance(readme, str) else 0
    has_readme = any(path.name.lower().startswith("readme") for path in path_objects) or bool(readme_length)
    has_gitignore = any(path.name.lower() == ".gitignore" for path in path_objects)
    dependency_files = [
        path.as_posix()
        for path in path_objects
        if path.name.lower() in DEPENDENCY_FILES
    ]
    root_file_count = sum(1 for path in path_objects if len(path.parts) == 1)
    large_files = [
        item for item in file_entries if isinstance(item.get("size"), int) and item["size"] >= 500_000
    ]
    long_lines: list[str] = []
    bare_excepts: list[str] = []
    debug_logs: list[str] = []
    typescript_any: list[str] = []
    for source_file in source_contents:
        path = source_file["path"]
        language = source_file.get("language", "")
        for line_number, line in enumerate(source_file["content"].splitlines(), start=1):
            location = f"{path}:{line_number}"
            if len(line) > 120:
                long_lines.append(location)
            if language == "Python" and re.match(r"^\s*except\s*:\s*(?:#.*)?$", line):
                bare_excepts.append(location)
            if language in {"JavaScript", "TypeScript"} and re.search(r"\bconsole\.(log|debug)\s*\(", line):
                debug_logs.append(location)
            if language == "TypeScript" and re.search(r":\s*any\b", line):
                typescript_any.append(location)

    # 100-point rubric: documentation 25, tests 25, source structure 25,
    # project hygiene 15, and source-language evidence 10.
    documentation_points = 25.0 if readme_length >= 300 else 15.0 if has_readme else 0.0
    test_points = 25.0 if len(test_files) >= 3 else 18.0 if test_files else 0.0
    structure_points = 0.0
    if len(source_files) >= 3:
        structure_points += 15.0
    elif source_files:
        structure_points += 8.0
    if any(len(path.parts) > 1 for path in source_files):
        structure_points += 10.0
    hygiene_points = (8.0 if has_gitignore else 0.0) + (7.0 if dependency_files else 0.0)
    language_points = min(10.0, len(language_counts) * 5.0)
    static_deduction = min(10.0, len(long_lines) * 0.5)
    static_deduction += min(10.0, len(bare_excepts) * 2.5)
    static_deduction += min(8.0, len(debug_logs) * 1.0)
    static_deduction += min(7.0, len(typescript_any) * 1.0)
    score = round(
        max(
            0.0,
            documentation_points
            + test_points
            + structure_points
            + hygiene_points
            + language_points
            - static_deduction,
        ),
        2,
    )

    findings: list[dict[str, str]] = []
    if not source_files:
        findings.append({
            "severity": "high",
            "title": "No recognized source files collected",
            "description": "The collected file tree does not contain a supported source-file extension.",
            "recommendation": "Confirm the repository contains source files and add support for its language if needed.",
        })
    if not has_readme:
        findings.append({
            "severity": "medium",
            "title": "README is missing",
            "description": "No README file or README content was collected.",
            "recommendation": "Add a README explaining the project, setup, usage, and key features.",
        })
    elif readme_length and readme_length < 300:
        findings.append({
            "severity": "low",
            "title": "README has limited detail",
            "description": "The collected README contains fewer than 300 characters.",
            "recommendation": "Expand the README with setup instructions, usage information, and architecture notes.",
        })
    if not test_files:
        findings.append({
            "severity": "medium",
            "title": "No test files detected",
            "description": "The collected file tree did not match common test-file or test-directory patterns.",
            "recommendation": "Add automated tests and keep them in a conventional test directory or filename pattern.",
        })
    if not has_gitignore:
        findings.append({
            "severity": "low",
            "title": ".gitignore is missing",
            "description": "No .gitignore file was found in the collected file tree.",
            "recommendation": "Add a .gitignore appropriate for the project's tools and generated files.",
        })
    if root_file_count > 15:
        findings.append({
            "severity": "low",
            "title": "Many files are stored at repository root",
            "description": f"{root_file_count} files were found at the repository root.",
            "recommendation": "Group source, tests, documentation, and configuration into clear directories where appropriate.",
        })
    if large_files:
        findings.append({
            "severity": "low",
            "title": "Large files may affect maintainability",
            "description": f"{len(large_files)} collected file(s) are at least 500 KB.",
            "recommendation": "Review whether generated, binary, or oversized files should be excluded or stored outside source control.",
        })
    if bare_excepts:
        findings.append({
            "severity": "medium",
            "title": "Bare Python exception handlers detected",
            "description": f"Bare `except:` handlers were found at {_locations(bare_excepts)}.",
            "recommendation": "Catch specific exception types and handle or log failures deliberately.",
        })
    if debug_logs:
        findings.append({
            "severity": "low",
            "title": "JavaScript or TypeScript debug logging detected",
            "description": f"console.log or console.debug calls were found at {_locations(debug_logs)}.",
            "recommendation": "Remove temporary debug logging or use the project's approved logging approach.",
        })
    if typescript_any:
        findings.append({
            "severity": "low",
            "title": "TypeScript any types detected",
            "description": f"Explicit `any` types were found at {_locations(typescript_any)}.",
            "recommendation": "Replace `any` with an interface, union, generic, or `unknown` where appropriate.",
        })
    if long_lines:
        findings.append({
            "severity": "low",
            "title": "Long source lines detected",
            "description": f"{len(long_lines)} source line(s) exceed 120 characters, including {_locations(long_lines)}.",
            "recommendation": "Wrap or refactor long lines to improve readability.",
        })

    coverage = _value(github_data, "coverage", {})
    coverage = coverage if isinstance(coverage, dict) else {}
    limitations = [
        "This assessment includes limited text-pattern checks; it does not calculate code complexity, duplication, or complete language-specific code-smell coverage."
    ]
    if coverage.get("tree_truncated") or _value(_value(github_data, "file_tree", {}), "truncated", False):
        limitations.append("The GitHub file tree was truncated, so some files may not have been assessed.")
    if not entries:
        limitations.append("No detailed file-tree entries were available for structure checks.")

    return {
        "score": score,
        "label": _level(score),
        "metrics": {
            "files_collected": len(file_entries),
            "source_files": len(source_files),
            "languages_detected": dict(language_counts),
            "test_files": len(test_files),
            "readme_present": has_readme,
            "readme_length": readme_length,
            "gitignore_present": has_gitignore,
            "dependency_files": dependency_files,
            "root_file_count": root_file_count,
            "large_files": len(large_files),
            "source_files_scanned": len(source_contents),
            "long_lines": len(long_lines),
            "bare_python_excepts": len(bare_excepts),
            "debug_logs": len(debug_logs),
            "typescript_any": len(typescript_any),
        },
        "findings": findings,
        "limitations": limitations,
    }
