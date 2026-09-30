"""Bounded OSV.dev vulnerability checks for exact dependency versions."""

from __future__ import annotations

import json
import re
from typing import Any

import httpx

from app.config import Settings, get_settings


class OSVClientError(RuntimeError):
    pass


def _source_files(source: Any) -> list[dict[str, str]]:
    values = source.get("source_files", []) if isinstance(source, dict) else getattr(source, "source_files", [])
    return [item for item in values if isinstance(item, dict) and isinstance(item.get("path"), str) and isinstance(item.get("content"), str)] if isinstance(values, list) else []


def extract_dependencies(source: Any) -> tuple[list[dict[str, str]], list[str]]:
    dependencies: list[dict[str, str]] = []
    limitations: list[str] = []
    for item in _source_files(source):
        name = item["path"].rsplit("/", 1)[-1].lower()
        if name == "requirements.txt":
            for line in item["content"].splitlines():
                match = re.match(r"^\s*([A-Za-z0-9_.-]+)==([A-Za-z0-9_.+!-]+)\s*$", line)
                if match:
                    dependencies.append({"name": match.group(1), "version": match.group(2), "ecosystem": "PyPI"})
            if any(line.strip() and "==" not in line and not line.lstrip().startswith("#") for line in item["content"].splitlines()):
                limitations.append("Only exact versions in requirements.txt can be checked by OSV.")
        elif name == "package.json":
            try:
                payload = json.loads(item["content"])
            except json.JSONDecodeError:
                limitations.append("package.json could not be parsed for OSV checks.")
                continue
            for section in ("dependencies", "devDependencies", "optionalDependencies"):
                for package, version in (payload.get(section) or {}).items():
                    if isinstance(package, str) and isinstance(version, str) and re.fullmatch(r"\d+(?:\.\d+){1,3}(?:[-+][A-Za-z0-9.-]+)?", version):
                        dependencies.append({"name": package, "version": version, "ecosystem": "npm"})
                    elif isinstance(version, str):
                        limitations.append("Only exact package.json versions can be checked by OSV.")
    unique = {(item["ecosystem"], item["name"].lower(), item["version"]): item for item in dependencies}
    return list(unique.values()), list(dict.fromkeys(limitations))


def evaluate_osv_vulnerabilities(source: Any, *, settings: Settings | None = None, client: httpx.Client | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    dependencies, limitations = extract_dependencies(source)
    dependencies = dependencies[: settings.osv_max_dependencies]
    if not dependencies:
        return {"findings": [], "metrics": {"dependencies_checked": 0, "vulnerabilities": 0}, "limitations": limitations or ["No exact dependency versions were available for OSV checking."]}
    owns_client = client is None
    http_client = client or httpx.Client(timeout=settings.osv_request_timeout_seconds)
    try:
        response = http_client.post(settings.osv_api_url, json={"queries": [{"package": {"name": item["name"], "ecosystem": item["ecosystem"]}, "version": item["version"]} for item in dependencies]})
        response.raise_for_status()
        results = response.json().get("results", [])
    except (httpx.HTTPError, ValueError) as exc:
        limitations.append("OSV vulnerability service was unavailable; dependency vulnerabilities were not checked.")
        return {"findings": [], "metrics": {"dependencies_checked": len(dependencies), "vulnerabilities": 0}, "limitations": limitations}
    finally:
        if owns_client:
            http_client.close()
    findings = []
    for dependency, result in zip(dependencies, results):
        for vulnerability in result.get("vulns", []) if isinstance(result, dict) else []:
            identifier = vulnerability.get("id", "OSV advisory")
            summary = str(vulnerability.get("summary") or "Known vulnerability")[:300]
            findings.append({"severity": "high", "title": f"Known vulnerability in {dependency['name']} {dependency['version']}", "description": f"{identifier}: {summary}", "recommendation": "Upgrade to a patched dependency version and review the linked OSV advisory."})
    return {"findings": findings, "metrics": {"dependencies_checked": len(dependencies), "vulnerabilities": len(findings)}, "limitations": limitations}
