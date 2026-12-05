import base64

import httpx
import pytest

from app.config import Settings
from services.github_client import (
    GitHubAuthenticationError,
    GitHubClient,
    GitHubEmptyRepositoryError,
    GitHubPrivateRepositoryError,
    GitHubRateLimitError,
    _sanitize_source_content,
)


def github_settings(**overrides):
    values = {
        "database_url": "postgresql://inspectra:test@localhost/inspectra_test",
        "github_max_retries": 1,
        "github_max_retry_delay_seconds": 10,
        "github_max_pages": 1,
        "github_token": "test-token",
        "_env_file": None,
    }
    values.update(overrides)
    return Settings(**values)


def test_collects_public_repository_evidence_with_expected_headers():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Accept"] == "application/vnd.github+json"
        assert request.headers["X-GitHub-Api-Version"] == "2026-03-10"
        assert request.headers["Authorization"] == "Bearer test-token"
        path = request.url.path
        responses = {
            "/repos/octo/repo": {
                "id": 123,
                "name": "repo",
                "html_url": "https://github.com/octo/repo",
                "private": False,
                "visibility": "public",
                "default_branch": "main",
                "language": "Python",
                "owner": {"login": "octo"},
                "description": "Test repository",
            },
            "/repos/octo/repo/commits/main": {
                "sha": "a" * 40,
            },
            "/repos/octo/repo/branches": [
                {
                    "name": "main",
                    "commit": {"sha": "a" * 40},
                    "protected": True,
                }
            ],
            "/repos/octo/repo/commits": [
                {
                    "sha": "a" * 40,
                    "author": {"login": "octo"},
                    "commit": {
                        "author": {
                            "name": "Octo",
                            "date": "2026-07-30T00:00:00Z",
                        },
                        "message": "Initial commit",
                    },
                    "parents": [],
                }
            ],
            "/repos/octo/repo/contributors": [
                {
                    "login": "octo",
                    "contributions": 1,
                    "type": "User",
                }
            ],
            "/repos/octo/repo/pulls": [
                {
                    "number": 1,
                    "title": "Feature",
                    "state": "closed",
                    "user": {"login": "octo"},
                    "created_at": "2026-07-29T00:00:00Z",
                    "updated_at": "2026-07-30T00:00:00Z",
                    "closed_at": "2026-07-30T00:00:00Z",
                    "merged_at": "2026-07-30T00:00:00Z",
                    "draft": False,
                }
            ],
            "/repos/octo/repo/pulls/1/reviews": [
                {
                    "user": {"login": "reviewer"},
                    "state": "APPROVED",
                    "submitted_at": "2026-07-30T00:00:00Z",
                    "commit_id": "a" * 40,
                }
            ],
            "/repos/octo/repo/languages": {"Python": 1000},
            f"/repos/octo/repo/git/trees/{'a' * 40}": {
                "truncated": False,
                "tree": [
                    {
                        "path": "app.py",
                        "type": "blob",
                        "size": 100,
                        "sha": "b" * 40,
                    }
                ],
            },
            "/repos/octo/repo/contents/app.py": {
                "encoding": "base64",
                "content": base64.b64encode(b"def hello():\n    return 'hello'\n").decode(),
            },
            "/repos/octo/repo/readme": {
                "encoding": "base64",
                "content": base64.b64encode(b"# Repo").decode(),
            },
            "/repos/octo/repo/actions/workflows": {
                "workflows": [
                    {
                        "id": 9,
                        "name": "CI",
                        "path": ".github/workflows/ci.yml",
                        "state": "active",
                    }
                ]
            },
        }
        return httpx.Response(200, json=responses[path])

    http_client = httpx.Client(
        base_url="https://api.github.com",
        transport=httpx.MockTransport(handler),
    )
    client = GitHubClient(
        settings=github_settings(),
        client=http_client,
        sleep=lambda _: None,
    )

    collected = client.collect_repository("octo", "repo")

    assert collected.github_repository_id == 123
    assert collected.commit_sha == "a" * 40
    assert collected.readme_text == "# Repo"
    assert collected.languages == {"Python": 1000}
    assert collected.branches[0]["protected"] is True
    assert collected.reviews[0]["state"] == "APPROVED"
    assert collected.file_tree["entries"][0]["path"] == "app.py"
    assert collected.source_files == [
        {
            "path": "app.py",
            "language": "Python",
            "content": "def hello():\n    return 'hello'\n",
        }
    ]
    assert collected.coverage["source_files_collected"] == 1


def test_source_content_masks_secret_like_values_before_persistence():
    content = "API_KEY = 'super-secret-value'\nnormal = 'safe'\n"

    sanitized = _sanitize_source_content(content)

    assert "super-secret-value" not in sanitized
    assert "<redacted-sensitive-value>" in sanitized


def test_private_repository_is_explicitly_rejected():
    transport = httpx.MockTransport(
        lambda _: httpx.Response(
            200,
            json={
                "private": True,
                "visibility": "private",
                "owner": {"login": "octo"},
            },
        )
    )
    client = GitHubClient(
        settings=github_settings(),
        client=httpx.Client(
            base_url="https://api.github.com",
            transport=transport,
        ),
        sleep=lambda _: None,
    )

    with pytest.raises(GitHubPrivateRepositoryError):
        client.collect_repository("octo", "private")


def test_empty_repository_is_explicitly_rejected_before_collecting_commits():
    transport = httpx.MockTransport(
        lambda _: httpx.Response(
            200,
            json={
                "private": False,
                "visibility": "public",
                "size": 0,
                "owner": {"login": "octo"},
            },
        )
    )
    client = GitHubClient(
        settings=github_settings(),
        client=httpx.Client(base_url="https://api.github.com", transport=transport),
        sleep=lambda _: None,
    )

    with pytest.raises(GitHubEmptyRepositoryError) as error:
        client.collect_repository("octo", "empty")

    assert error.value.error_code == "empty_repository_not_supported"


def test_rejected_server_token_has_specific_safe_error():
    client = GitHubClient(
        settings=github_settings(),
        client=httpx.Client(
            base_url="https://api.github.com",
            transport=httpx.MockTransport(
                lambda _: httpx.Response(
                    401,
                    json={"message": "Bad credentials"},
                )
            ),
        ),
        sleep=lambda _: None,
    )

    with pytest.raises(GitHubAuthenticationError) as error:
        client._request_json("/user")

    assert error.value.error_code == "github_authentication_failed"


def test_rate_limit_uses_retry_after_without_sleeping_past_worker_limit():
    slept = []
    transport = httpx.MockTransport(
        lambda _: httpx.Response(
            429,
            headers={"Retry-After": "120"},
            json={"message": "rate limit exceeded"},
        )
    )
    client = GitHubClient(
        settings=github_settings(),
        client=httpx.Client(
            base_url="https://api.github.com",
            transport=transport,
        ),
        sleep=slept.append,
    )

    with pytest.raises(GitHubRateLimitError) as error:
        client._request_json("/rate_limit")

    assert error.value.retry_after == 120
    assert slept == []


def test_transient_server_failure_retries_with_bounded_backoff():
    attempts = 0
    slept = []

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(503, json={"message": "unavailable"})
        return httpx.Response(200, json={"ok": True})

    client = GitHubClient(
        settings=github_settings(),
        client=httpx.Client(
            base_url="https://api.github.com",
            transport=httpx.MockTransport(handler),
        ),
        sleep=slept.append,
    )

    assert client._request_json("/test") == {"ok": True}
    assert attempts == 2
    assert slept == [1]
