import pathlib
import sys
import uuid

import pytest
from fastapi.testclient import TestClient


SERVER_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(SERVER_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVER_ROOT))

from app.database import SessionLocal
from app.main import app
from app.models import AuditEvent, User


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def repository_users():
    suffix = uuid.uuid4().hex
    emails = {
        "owner": f"repo-owner-{suffix}@example.com",
        "other": f"repo-other-{suffix}@example.com",
        "admin": f"repo-admin-{suffix}@example.com",
    }
    try:
        yield emails
    finally:
        with SessionLocal() as db:
            users = db.query(User).filter(User.email.in_(emails.values())).all()
            user_ids = [user.user_id for user in users]
            public_ids = [str(user.public_id) for user in users]
            if user_ids or public_ids:
                db.query(AuditEvent).filter(
                    (AuditEvent.actor_user_id.in_(user_ids))
                    | (AuditEvent.resource_id.in_(public_ids))
                ).delete(synchronize_session=False)
            for user in users:
                db.delete(user)
            db.commit()


def register(client: TestClient, email: str) -> str:
    password = "RepositoryPassword123!"
    response = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Repository Test User",
            "email": email,
            "password": password,
            "password_confirmation": password,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["access_token"]


def test_repository_crud_pagination_ownership_and_admin_access(
    repository_users,
):
    with TestClient(app) as client:
        owner_token = register(client, repository_users["owner"])
        other_token = register(client, repository_users["other"])
        admin_token = register(client, repository_users["admin"])

        with SessionLocal() as db:
            admin = (
                db.query(User)
                .filter(User.email == repository_users["admin"])
                .one()
            )
            admin.role = "administrator"
            db.commit()

        created = client.post(
            "/api/v1/repositories",
            json={"github_url": "https://GitHub.com/Octo/Inspectra.git"},
            headers=bearer(owner_token),
        )
        assert created.status_code == 201, created.text
        repository = created.json()
        repository_id = repository["repository_id"]
        uuid.UUID(repository_id)
        assert (
            repository["repository_url"]
            == "https://github.com/Octo/Inspectra"
        )
        assert repository["status"] == "submitted"

        duplicate = client.post(
            "/api/v1/repositories",
            json={"github_url": "https://github.com/octo/inspectra"},
            headers=bearer(owner_token),
        )
        assert duplicate.status_code == 409

        second = client.post(
            "/api/v1/repositories",
            json={"github_url": "https://github.com/octo/another-repo"},
            headers=bearer(owner_token),
        )
        assert second.status_code == 201

        first_page = client.get(
            "/api/v1/repositories?page=1&page_size=1&sort=repository_name&order=asc",
            headers=bearer(owner_token),
        )
        assert first_page.status_code == 200
        assert first_page.json()["pagination"]["total_items"] == 2
        assert first_page.json()["pagination"]["total_pages"] == 2
        assert len(first_page.json()["items"]) == 1

        search = client.get(
            "/api/v1/repositories?search=another",
            headers=bearer(owner_token),
        )
        assert search.status_code == 200
        assert search.json()["pagination"]["total_items"] == 1

        hidden_from_other = client.get(
            f"/api/v1/repositories/{repository_id}",
            headers=bearer(other_token),
        )
        assert hidden_from_other.status_code == 404
        forbidden_delete = client.delete(
            f"/api/v1/repositories/{repository_id}",
            headers=bearer(other_token),
        )
        assert forbidden_delete.status_code == 404

        visible_to_admin = client.get(
            f"/api/v1/repositories/{repository_id}",
            headers=bearer(admin_token),
        )
        assert visible_to_admin.status_code == 200
        admin_list = client.get(
            "/api/v1/repositories?search=Inspectra",
            headers=bearer(admin_token),
        )
        assert admin_list.status_code == 200
        assert any(
            item["repository_id"] == repository_id
            for item in admin_list.json()["items"]
        )

        deleted = client.delete(
            f"/api/v1/repositories/{repository_id}",
            headers=bearer(owner_token),
        )
        assert deleted.status_code == 204
        assert (
            client.get(
                f"/api/v1/repositories/{repository_id}",
                headers=bearer(owner_token),
            ).status_code
            == 404
        )

        resubmitted = client.post(
            "/api/v1/repositories",
            json={"github_url": "https://github.com/octo/inspectra"},
            headers=bearer(owner_token),
        )
        assert resubmitted.status_code == 201

        with SessionLocal() as db:
            owner = (
                db.query(User)
                .filter(User.email == repository_users["owner"])
                .one()
            )
            actions = {
                event.action
                for event in db.query(AuditEvent)
                .filter(AuditEvent.actor_user_id == owner.user_id)
                .all()
            }
            assert {"repository.create", "repository.delete"}.issubset(
                actions
            )


def test_hr_reviewer_can_submit_an_external_public_repository(repository_users):
    with TestClient(app) as client:
        reviewer_token = register(client, repository_users["owner"])
        with SessionLocal() as db:
            reviewer = db.query(User).filter(User.email == repository_users["owner"]).one()
            reviewer.role = "reviewer"
            db.commit()
        response = client.post(
            "/api/v1/repositories",
            json={"github_url": "https://github.com/octo/external-candidate-repository"},
            headers=bearer(reviewer_token),
        )
        assert response.status_code == 201, response.text
        assert response.json()["owner_name"] == "octo"

        listing = client.get("/api/v1/repositories", headers=bearer(reviewer_token))
        assert listing.status_code == 200
        assert listing.json()["pagination"]["total_items"] == 1


@pytest.mark.parametrize(
    "url",
    [
        "http://github.com/owner/repo",
        "https://gitlab.com/owner/repo",
        "https://github.com/owner",
        "https://github.com/owner/repo/issues",
        "https://github.com/owner/repo?tab=readme",
        "https://user:pass@github.com/owner/repo",
        "https://github.com/owner%2Frepo",
    ],
)
def test_invalid_github_urls_are_rejected(url):
    from services.github_service import (
        InvalidGitHubUrl,
        canonicalize_github_url,
    )

    with pytest.raises(InvalidGitHubUrl):
        canonicalize_github_url(url)
