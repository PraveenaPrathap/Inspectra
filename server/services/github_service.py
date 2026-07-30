from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional, Tuple
from urllib.parse import urlsplit


OWNER_PATTERN = re.compile(
    r"^(?!-)(?!.*--)[A-Za-z0-9-]{1,39}(?<!-)$"
)
REPOSITORY_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,100}$")


class InvalidGitHubUrl(ValueError):
    pass


@dataclass(frozen=True)
class GitHubRepositoryReference:
    owner: str
    repository: str
    canonical_url: str
    canonical_key: str


def canonicalize_github_url(url: str) -> GitHubRepositoryReference:
    raw_url = url.strip()
    if not raw_url:
        raise InvalidGitHubUrl("GitHub URL is required")

    parsed = urlsplit(raw_url)
    if parsed.scheme.lower() != "https":
        raise InvalidGitHubUrl("GitHub URL must use HTTPS")
    if parsed.hostname is None or parsed.hostname.lower() != "github.com":
        raise InvalidGitHubUrl("Only github.com repository URLs are supported")
    try:
        port = parsed.port
    except ValueError as exc:
        raise InvalidGitHubUrl("Invalid GitHub URL port") from exc
    if parsed.username or parsed.password or port:
        raise InvalidGitHubUrl("GitHub URL cannot contain credentials or a port")
    if parsed.query or parsed.fragment:
        raise InvalidGitHubUrl("GitHub URL cannot contain a query or fragment")
    if "%" in parsed.path:
        raise InvalidGitHubUrl("Encoded GitHub paths are not supported")

    path = parsed.path.strip("/")
    parts = path.split("/")
    if len(parts) != 2 or not all(parts):
        raise InvalidGitHubUrl(
            "GitHub URL must contain exactly an owner and repository"
        )

    owner, repository = parts
    if repository.lower().endswith(".git"):
        repository = repository[:-4]

    if not OWNER_PATTERN.fullmatch(owner):
        raise InvalidGitHubUrl("Invalid GitHub owner name")
    if not REPOSITORY_PATTERN.fullmatch(repository):
        raise InvalidGitHubUrl("Invalid GitHub repository name")

    canonical_url = f"https://github.com/{owner}/{repository}"
    canonical_key = f"{owner.lower()}/{repository.lower()}"
    return GitHubRepositoryReference(
        owner=owner,
        repository=repository,
        canonical_url=canonical_url,
        canonical_key=canonical_key,
    )


def parse_github_url(url: str) -> Tuple[Optional[str], Optional[str]]:
    """Compatibility wrapper used by existing service tests."""
    try:
        reference = canonicalize_github_url(url)
    except InvalidGitHubUrl:
        return None, None
    return reference.owner, reference.repository
