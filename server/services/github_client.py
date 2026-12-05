from __future__ import annotations

import base64
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable
from urllib.parse import quote

import httpx

from app.config import Settings, get_settings


SOURCE_FILE_EXTENSIONS = {
    ".py": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".java": "Java",
}
DEPENDENCY_MANIFESTS = {"requirements.txt", "package.json"}
EXCLUDED_SOURCE_DIRECTORIES = {
    ".git",
    ".next",
    "build",
    "coverage",
    "dist",
    "node_modules",
    "vendor",
    "venv",
    ".venv",
}
SENSITIVE_VALUE_ASSIGNMENT = re.compile(
    r"(?im)^(\s*(?:api[_-]?key|secret|token|password|passwd|client[_-]?secret)\s*[:=]\s*[\"']?)([^\s\"'#]{8,})([\"']?[^\n]*)$"
)
PRIVATE_KEY_BLOCK = re.compile(
    r"-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----.*?-----END (?:[A-Z ]+ )?PRIVATE KEY-----",
    re.DOTALL,
)


def _sanitize_source_content(content: str) -> str:
    """Prevent likely credential values from becoming persistent evidence."""

    content = PRIVATE_KEY_BLOCK.sub("<redacted-private-key>", content)
    return SENSITIVE_VALUE_ASSIGNMENT.sub(
        lambda match: match.group(1) + "<redacted-sensitive-value>" + match.group(3),
        content,
    )


class GitHubClientError(RuntimeError):
    error_code = "github_error"
    retryable = False


class GitHubNotFoundError(GitHubClientError):
    error_code = "repository_not_found_or_inaccessible"


class GitHubPrivateRepositoryError(GitHubClientError):
    error_code = "private_repository_not_supported"


class GitHubEmptyRepositoryError(GitHubClientError):
    error_code = "empty_repository_not_supported"


class GitHubAuthenticationError(GitHubClientError):
    error_code = "github_authentication_failed"


class GitHubRateLimitError(GitHubClientError):
    error_code = "github_rate_limited"
    retryable = True

    def __init__(self, retry_after: int):
        super().__init__("GitHub rate limit exceeded")
        self.retry_after = max(1, retry_after)


class GitHubTransientError(GitHubClientError):
    error_code = "github_temporarily_unavailable"
    retryable = True


class GitHubResponseError(GitHubClientError):
    error_code = "github_response_error"


@dataclass(frozen=True)
class CollectedRepository:
    github_repository_id: int
    owner: str
    name: str
    canonical_url: str
    visibility: str
    default_branch: str
    primary_language: str | None
    commit_sha: str
    metadata: dict[str, Any]
    languages: dict[str, int]
    branches: list[dict[str, Any]]
    commits: list[dict[str, Any]]
    contributors: list[dict[str, Any]]
    pull_requests: list[dict[str, Any]]
    reviews: list[dict[str, Any]]
    workflows: list[dict[str, Any]]
    file_tree: dict[str, Any]
    source_files: list[dict[str, str]]
    readme_text: str | None
    coverage: dict[str, Any]


class GitHubClient:
    def __init__(
        self,
        *,
        settings: Settings | None = None,
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
        now: Callable[[], float] = time.time,
    ):
        self.settings = settings or get_settings()
        self.sleep = sleep
        self.now = now
        self._owns_client = client is None
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": self.settings.github_api_version,
            "User-Agent": "Inspectra",
        }
        if self.settings.github_token:
            headers["Authorization"] = (
                "Bearer "
                + self.settings.github_token.get_secret_value()
            )
        if client is None:
            self.client = httpx.Client(
                base_url=self.settings.github_api_url,
                headers=headers,
                timeout=self.settings.github_request_timeout_seconds,
                follow_redirects=False,
            )
        else:
            client.headers.update(headers)
            self.client = client

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def _retry_delay(self, response: httpx.Response, attempt: int) -> int:
        retry_after = response.headers.get("Retry-After")
        if retry_after and retry_after.isdigit():
            return max(1, int(retry_after))

        remaining = response.headers.get("X-RateLimit-Remaining")
        reset = response.headers.get("X-RateLimit-Reset")
        if remaining == "0" and reset and reset.isdigit():
            return max(1, int(reset) - int(self.now()))
        return min(2**attempt, self.settings.github_max_retry_delay_seconds)

    def _request_json(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
    ) -> Any:
        last_error: Exception | None = None
        for attempt in range(self.settings.github_max_retries + 1):
            try:
                response = self.client.get(path, params=params)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_error = exc
                if attempt >= self.settings.github_max_retries:
                    raise GitHubTransientError(
                        "GitHub request failed after retries"
                    ) from exc
                self.sleep(min(2**attempt, self.settings.github_max_retry_delay_seconds))
                continue

            if response.status_code == 404:
                raise GitHubNotFoundError(
                    "Repository or GitHub resource was not found"
                )
            if response.status_code == 401:
                raise GitHubAuthenticationError(
                    "Configured GitHub token was rejected"
                )
            if response.status_code in {403, 429} and (
                response.headers.get("X-RateLimit-Remaining") == "0"
                or response.status_code == 429
                or "rate limit" in response.text.lower()
            ):
                delay = self._retry_delay(response, attempt)
                if (
                    attempt >= self.settings.github_max_retries
                    or delay > self.settings.github_max_retry_delay_seconds
                ):
                    raise GitHubRateLimitError(delay)
                self.sleep(delay)
                continue
            if response.status_code >= 500:
                if attempt >= self.settings.github_max_retries:
                    raise GitHubTransientError(
                        "GitHub is temporarily unavailable"
                    )
                self.sleep(min(2**attempt, self.settings.github_max_retry_delay_seconds))
                continue
            if response.status_code >= 400:
                raise GitHubResponseError(
                    f"GitHub returned HTTP {response.status_code}"
                )
            try:
                return response.json()
            except ValueError as exc:
                raise GitHubResponseError(
                    "GitHub returned invalid JSON"
                ) from exc

        raise GitHubTransientError("GitHub request failed") from last_error

    def _paginate(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        max_pages: int | None = None,
    ) -> tuple[list[dict[str, Any]], bool]:
        page_limit = max_pages or self.settings.github_max_pages
        collected: list[dict[str, Any]] = []
        truncated = False
        for page in range(1, page_limit + 1):
            page_params = {
                **(params or {}),
                "per_page": 100,
                "page": page,
            }
            payload = self._request_json(path, params=page_params)
            if not isinstance(payload, list):
                raise GitHubResponseError(
                    "GitHub returned an unexpected paginated response"
                )
            collected.extend(payload)
            if len(payload) < 100:
                return collected, False
        if len(collected) == page_limit * 100:
            truncated = True
        return collected, truncated

    def _optional_json(
        self,
        path: str,
        *,
        default: Any,
        params: dict[str, Any] | None = None,
    ) -> Any:
        try:
            return self._request_json(path, params=params)
        except (GitHubNotFoundError, GitHubResponseError):
            return default

    def _collect_source_files(
        self,
        base: str,
        commit_sha: str,
        tree_entries: list[dict[str, Any]],
    ) -> tuple[list[dict[str, str]], dict[str, int]]:
        """Fetch a small, text-only allowlist of source files for analysis."""

        candidates: list[dict[str, Any]] = []
        skipped_by_size = 0
        for entry in tree_entries:
            path = entry.get("path")
            size = entry.get("size")
            if (
                entry.get("type") != "blob"
                or not isinstance(path, str)
                or not isinstance(size, int)
            ):
                continue
            parts = {part.lower() for part in path.split("/")}
            extension = "." + path.rsplit(".", 1)[-1].lower() if "." in path else ""
            is_dependency_manifest = path.rsplit("/", 1)[-1].lower() in DEPENDENCY_MANIFESTS
            if (extension not in SOURCE_FILE_EXTENSIONS and not is_dependency_manifest) or parts & EXCLUDED_SOURCE_DIRECTORIES:
                continue
            if size > self.settings.github_max_source_file_bytes:
                skipped_by_size += 1
                continue
            candidates.append(entry)

        candidates.sort(key=lambda item: str(item["path"]).lower())
        selected = candidates[: self.settings.github_max_source_files]
        source_files: list[dict[str, str]] = []
        total_bytes = 0
        unavailable = 0
        for entry in selected:
            path = str(entry["path"])
            payload = self._optional_json(
                f"{base}/contents/{quote(path, safe='/')}",
                default=None,
                params={"ref": commit_sha},
            )
            if not isinstance(payload, dict) or payload.get("encoding") != "base64":
                unavailable += 1
                continue
            try:
                decoded = base64.b64decode(payload.get("content", ""), validate=False)
            except (ValueError, TypeError):
                unavailable += 1
                continue
            if (
                not decoded
                or b"\x00" in decoded
                or total_bytes + len(decoded) > self.settings.github_max_source_total_bytes
            ):
                unavailable += 1
                continue
            extension = "." + path.rsplit(".", 1)[-1].lower()
            source_files.append(
                {
                    "path": path,
                    "language": SOURCE_FILE_EXTENSIONS.get(extension, "Dependency manifest"),
                    "content": _sanitize_source_content(
                        decoded.decode("utf-8", errors="replace")
                    ),
                }
            )
            total_bytes += len(decoded)

        return source_files, {
            "source_files_eligible": len(candidates),
            "source_files_collected": len(source_files),
            "source_files_skipped_by_size": skipped_by_size,
            "source_files_skipped_by_count": max(0, len(candidates) - len(selected)),
            "source_files_unavailable": unavailable,
            "source_file_bytes_collected": total_bytes,
        }

    def collect_repository(
        self,
        owner: str,
        repository: str,
    ) -> CollectedRepository:
        base = f"/repos/{owner}/{repository}"
        metadata = self._request_json(base)
        if metadata.get("private") or metadata.get("visibility") == "private":
            raise GitHubPrivateRepositoryError(
                "Private repositories are not supported"
            )
        if metadata.get("size") == 0:
            raise GitHubEmptyRepositoryError(
                "This GitHub repository is empty. Add and push at least one commit before running an analysis."
            )

        canonical_owner = metadata["owner"]["login"]
        canonical_name = metadata["name"]
        default_branch = metadata["default_branch"]
        head = self._request_json(
            f"{base}/commits/{default_branch}"
        )
        commit_sha = head["sha"]

        raw_branches, branches_truncated = self._paginate(
            f"{base}/branches"
        )
        raw_commits, commits_truncated = self._paginate(
            f"{base}/commits",
            params={"sha": commit_sha},
        )
        raw_contributors, contributors_truncated = self._paginate(
            f"{base}/contributors",
            params={"anon": "true"},
        )
        raw_pulls, pulls_truncated = self._paginate(
            f"{base}/pulls",
            params={"state": "all", "sort": "updated", "direction": "desc"},
            max_pages=min(2, self.settings.github_max_pages),
        )
        languages = self._optional_json(
            f"{base}/languages",
            default={},
        )
        tree = self._optional_json(
            f"{base}/git/trees/{commit_sha}",
            params={"recursive": "1"},
            default={"tree": [], "truncated": True},
        )
        readme = self._optional_json(
            f"{base}/readme",
            params={"ref": commit_sha},
            default=None,
        )
        workflow_payload = self._optional_json(
            f"{base}/actions/workflows",
            params={"per_page": 100},
            default={"workflows": []},
        )

        reviews: list[dict[str, Any]] = []
        for pull in raw_pulls[:20]:
            raw_reviews, _ = self._paginate(
                f"{base}/pulls/{pull['number']}/reviews",
                max_pages=1,
            )
            reviews.extend(
                {
                    "pull_request_number": pull["number"],
                    "reviewer": (review.get("user") or {}).get("login"),
                    "state": review.get("state"),
                    "submitted_at": review.get("submitted_at"),
                    "commit_id": review.get("commit_id"),
                }
                for review in raw_reviews
            )

        readme_text = None
        if readme and readme.get("encoding") == "base64":
            try:
                decoded = base64.b64decode(
                    readme.get("content", ""),
                    validate=False,
                )
                readme_text = decoded.decode("utf-8", errors="replace")[:200_000]
            except (ValueError, TypeError):
                readme_text = None

        branch_evidence = [
            {
                "name": branch.get("name"),
                "commit_sha": (branch.get("commit") or {}).get("sha"),
                "protected": bool(branch.get("protected")),
            }
            for branch in raw_branches
        ]
        commit_evidence = [
            {
                "sha": commit.get("sha"),
                "author_login": (commit.get("author") or {}).get("login"),
                "author_name": (
                    (commit.get("commit") or {}).get("author") or {}
                ).get("name"),
                "authored_at": (
                    (commit.get("commit") or {}).get("author") or {}
                ).get("date"),
                "message": (
                    (commit.get("commit") or {}).get("message") or ""
                )[:2_000],
                "parent_shas": [
                    parent.get("sha")
                    for parent in commit.get("parents", [])
                ],
            }
            for commit in raw_commits
        ]
        contributor_evidence = [
            {
                "login": contributor.get("login"),
                "contributions": contributor.get("contributions"),
                "type": contributor.get("type"),
            }
            for contributor in raw_contributors
        ]
        pull_evidence = [
            {
                "number": pull.get("number"),
                "title": pull.get("title"),
                "state": pull.get("state"),
                "author": (pull.get("user") or {}).get("login"),
                "created_at": pull.get("created_at"),
                "updated_at": pull.get("updated_at"),
                "closed_at": pull.get("closed_at"),
                "merged_at": pull.get("merged_at"),
                "draft": bool(pull.get("draft")),
            }
            for pull in raw_pulls
        ]
        workflow_evidence = [
            {
                "id": workflow.get("id"),
                "name": workflow.get("name"),
                "path": workflow.get("path"),
                "state": workflow.get("state"),
            }
            for workflow in workflow_payload.get("workflows", [])
        ]
        tree_evidence = {
            "truncated": bool(tree.get("truncated")),
            "entries": [
                {
                    "path": entry.get("path"),
                    "type": entry.get("type"),
                    "size": entry.get("size"),
                    "sha": entry.get("sha"),
                }
                for entry in tree.get("tree", [])
            ],
        }
        source_files, source_coverage = self._collect_source_files(
            base,
            commit_sha,
            tree_evidence["entries"],
        )

        safe_metadata = {
            key: metadata.get(key)
            for key in (
                "description",
                "fork",
                "archived",
                "disabled",
                "is_template",
                "size",
                "stargazers_count",
                "watchers_count",
                "forks_count",
                "open_issues_count",
                "subscribers_count",
                "license",
                "topics",
                "created_at",
                "updated_at",
                "pushed_at",
            )
        }
        coverage = {
            "branches_truncated": branches_truncated,
            "commits_truncated": commits_truncated,
            "contributors_truncated": contributors_truncated,
            "pull_requests_truncated": pulls_truncated,
            "reviews_limited_to_pull_requests": 20,
            "tree_truncated": bool(tree.get("truncated")),
            **source_coverage,
            "collected_at": datetime.now(timezone.utc).isoformat(),
        }

        return CollectedRepository(
            github_repository_id=int(metadata["id"]),
            owner=canonical_owner,
            name=canonical_name,
            canonical_url=metadata["html_url"],
            visibility="public",
            default_branch=default_branch,
            primary_language=metadata.get("language"),
            commit_sha=commit_sha,
            metadata=safe_metadata,
            languages=languages,
            branches=branch_evidence,
            commits=commit_evidence,
            contributors=contributor_evidence,
            pull_requests=pull_evidence,
            reviews=reviews,
            workflows=workflow_evidence,
            file_tree=tree_evidence,
            source_files=source_files,
            readme_text=readme_text,
            coverage=coverage,
        )
