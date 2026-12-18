"""Gemini-powered, evidence-bound advisory summaries.

This module deliberately sends only the calculated analysis results and a
small, structured subset of public repository metadata to the AI provider.
It must never be used to send source files, README text, access tokens, CVs,
passwords, or any other user-provided private data.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from app.config import get_settings
from app.models import AnalysisResult, Repository, RepositorySnapshot


class AIInsightUnavailableError(RuntimeError):
    """Raised when the optional AI integration has not been enabled."""


class AIInsightGenerationError(RuntimeError):
    """Raised when a provider cannot return a usable advisory response."""


@dataclass(frozen=True)
class AIInsight:
    """The provider-independent response shape returned to the API layer."""

    summary: str
    strengths: list[str]
    risks: list[str]
    next_steps: list[str]
    disclaimer: str
    provider: str
    model: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "summary": self.summary,
            "strengths": self.strengths,
            "risks": self.risks,
            "next_steps": self.next_steps,
            "disclaimer": self.disclaimer,
            "provider": self.provider,
            "model": self.model,
        }


DEFAULT_DISCLAIMER = (
    "AI-assisted advisory insight based only on the collected evidence. "
    "It does not change calculated scores or replace human review."
)


def _safe_provider_error(exc: Exception) -> str:
    """Return a useful public error without returning provider request details."""
    detail = str(exc).lower()
    if "429" in detail or "resource_exhausted" in detail or "quota" in detail:
        return "Gemini quota is temporarily unavailable. Check AI Studio usage or try again later."
    if "503" in detail or "unavailable" in detail or "high demand" in detail:
        return "Gemini is temporarily busy. Please try again shortly."
    if "401" in detail or "403" in detail or "api key" in detail or "permission" in detail:
        return "Gemini rejected this API key or the key does not have access to the selected project."
    if "404" in detail or "not_found" in detail or "model" in detail and "not found" in detail:
        return "The configured Gemini model is unavailable for this API key. Check AI_MODEL in server/.env."
    if "timeout" in detail or "timed out" in detail or "connect" in detail:
        return "Inspectra could not reach Gemini. Check your internet connection and try again."
    return "Gemini could not generate an insight. Try again shortly."


def _is_temporary_provider_error(exc: Exception) -> bool:
    detail = str(exc).lower()
    return "503" in detail or "unavailable" in detail or "high demand" in detail


def _clean_text(value: Any, *, limit: int) -> str:
    """Convert untrusted provider text into a bounded, display-safe string."""
    if not isinstance(value, str):
        return ""
    return " ".join(value.split())[:limit]


def _bounded_list(value: Any, *, item_limit: int = 280, max_items: int = 3) -> list[str]:
    if not isinstance(value, list):
        return []
    items: list[str] = []
    for item in value:
        cleaned = _clean_text(item, limit=item_limit)
        if cleaned:
            items.append(cleaned)
        if len(items) >= max_items:
            break
    return items


def _number(value: Decimal | float | int | None) -> float | None:
    return float(value) if value is not None else None


def build_evidence_context(
    repository: Repository,
    analysis: AnalysisResult,
    snapshot: RepositorySnapshot | None,
) -> dict[str, Any]:
    """Create the strictly allow-listed data set that may leave Inspectra.

    Do not expand this casually: the purpose is an advisory explanation of
    already-calculated results, not code inspection by a third party.
    """
    # A short explanation does not need every finding verbatim.  Keeping this
    # compact provides a responsive UI and reduces third-party data exposure.
    findings = sorted(analysis.findings, key=lambda item: item.finding_id)[:6]
    languages = snapshot.languages if snapshot and isinstance(snapshot.languages, dict) else {}
    return {
        "repository": {
            "name": repository.repository_name or "Unnamed repository",
            "owner": repository.owner_name or "Unknown owner",
            "primary_language": repository.language,
            "default_branch": snapshot.default_branch if snapshot else repository.default_branch,
            "commit_sha": snapshot.commit_sha[:12] if snapshot else None,
        },
        "scores": {
            "final": _number(analysis.final_score),
            "contribution": _number(analysis.contribution_score),
            "code_quality": _number(analysis.code_quality_score),
            "security": _number(analysis.security_score),
            "risk_level": analysis.risk_level,
        },
        "evidence_counts": {
            "commits": len(snapshot.commits) if snapshot and isinstance(snapshot.commits, list) else 0,
            "contributors": len(snapshot.contributors) if snapshot and isinstance(snapshot.contributors, list) else 0,
            "branches": len(snapshot.branches) if snapshot and isinstance(snapshot.branches, list) else 0,
            "pull_requests": len(snapshot.pull_requests) if snapshot and isinstance(snapshot.pull_requests, list) else 0,
            "languages": {str(name)[:80]: size for name, size in list(languages.items())[:10]},
        },
        "findings": [
            {
                "category": finding.category,
                "severity": finding.severity,
                "title": _clean_text(finding.title, limit=120),
                "description": _clean_text(finding.description, limit=180),
                "recommendation": _clean_text(finding.recommendation, limit=160),
            }
            for finding in findings
        ],
        "assessment_limitations": [
            "The assessment is evidence-based and cannot conclusively prove authorship.",
            "The code-quality and security checks are lightweight repository-level checks, not a professional static-security audit.",
        ],
    }


def _prompt_for(context: dict[str, Any]) -> str:
    evidence = json.dumps(context, ensure_ascii=False, separators=(",", ":"))
    return f"""You are Inspectra's repository-assessment assistant.
Write an advisory insight using ONLY the evidence JSON below.

Rules:
- Do not invent facts, scores, vulnerabilities, authorship claims, or conclusions not supported by this JSON.
- Do not recalculate, modify, or recommend a different numeric score.
- Do not say that the result proves the developer wrote the code.
- Treat security findings as indicators requiring verification, not confirmed vulnerabilities.
- Keep the response concise and useful to a student, reviewer, or recruiter.
- Return JSON only, with exactly these keys: summary, strengths, risks, next_steps.
- summary must be no more than 700 characters; each list must contain at most three short strings.

Evidence JSON:
{evidence}"""


def _parse_provider_response(raw_text: str, *, provider: str, model: str) -> AIInsight:
    text = raw_text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        if text.rstrip().endswith("```"):
            text = text.rstrip()[:-3]
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise AIInsightGenerationError("AI provider returned an invalid response") from exc

    summary = _clean_text(payload.get("summary"), limit=700)
    if not summary:
        raise AIInsightGenerationError("AI provider returned an incomplete response")
    return AIInsight(
        summary=summary,
        strengths=_bounded_list(payload.get("strengths")),
        risks=_bounded_list(payload.get("risks")),
        next_steps=_bounded_list(payload.get("next_steps")),
        disclaimer=DEFAULT_DISCLAIMER,
        provider=provider,
        model=model,
    )


def generate_ai_insight(context: dict[str, Any]) -> AIInsight:
    """Generate an advisory insight without exposing secrets in errors or logs."""
    settings = get_settings()
    provider = (settings.ai_provider or "").lower()
    if not settings.ai_enabled:
        raise AIInsightUnavailableError("AI insights are not enabled")
    if provider != "gemini":
        raise AIInsightUnavailableError("Configured AI provider is not supported")
    if not settings.ai_api_key or not settings.ai_model:
        raise AIInsightUnavailableError("AI insight configuration is incomplete")

    try:
        from google import genai
        from google.genai import types

        # The SDK otherwise retries temporary 503 failures several times with
        # exponential backoff.  A web request can then outlive the Next.js
        # proxy connection before our configured fallback gets a chance.
        client = genai.Client(
            api_key=settings.ai_api_key.get_secret_value(),
            http_options=types.HttpOptions(
                timeout=min(settings.ai_request_timeout_seconds, 30) * 1000,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
        prompt = _prompt_for(context)
        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.2,
            max_output_tokens=350,
            thinking_config=types.ThinkingConfig(thinking_level="low"),
        )
        used_model = settings.ai_model
        try:
            response = client.models.generate_content(
                model=used_model,
                contents=prompt,
                config=config,
            )
        except Exception as primary_error:
            fallback_model = settings.ai_fallback_model
            if (
                not _is_temporary_provider_error(primary_error)
                or not fallback_model
                or fallback_model == used_model
            ):
                raise
            used_model = fallback_model
            response = client.models.generate_content(
                model=used_model,
                contents=prompt,
                config=config,
            )
        return _parse_provider_response(
            response.text or "",
            provider=provider,
            model=used_model,
        )
    except AIInsightGenerationError:
        raise
    except Exception as exc:
        # Do not leak provider internals, API keys, or raw request data to clients.
        raise AIInsightGenerationError(_safe_provider_error(exc)) from exc
