import pathlib
import sys
import uuid
from datetime import datetime, timezone

from fastapi.testclient import TestClient


SERVER_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(SERVER_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVER_ROOT))

from app.database import SessionLocal
from app.main import app
from app.models import AuditEvent, Finding, Repository, RepositorySnapshot, User


def test_contribution_findings_are_saved_and_returned():
    email = f"analysis-api-{uuid.uuid4().hex}@example.com"
    repository_public_id = None
    try:
        with TestClient(app) as client:
            registration = client.post(
                "/api/v1/auth/register",
                json={
                    "name": "Analysis API User",
                    "email": email,
                    "password": "AnalysisPassword123!",
                    "password_confirmation": "AnalysisPassword123!",
                },
            )
            assert registration.status_code == 201, registration.text
            headers = {
                "Authorization": f"Bearer {registration.json()['access_token']}"
            }
            created = client.post(
                "/api/v1/repositories",
                json={"github_url": "https://github.com/octo/analysis-repo"},
                headers=headers,
            )
            assert created.status_code == 201, created.text
            repository_public_id = created.json()["repository_id"]

            with SessionLocal() as db:
                repository = (
                    db.query(Repository)
                    .filter(Repository.public_id == repository_public_id)
                    .one()
                )
                snapshot = RepositorySnapshot(
                    repository_id=repository.repository_id,
                    github_repository_id=123,
                    commit_sha="a" * 40,
                    default_branch="main",
                    github_metadata={},
                    languages={"Python": 100},
                    branches=[{"name": "main"}],
                    commits=[
                        {
                            "sha": str(index),
                            "message": "update",
                            "authored_at": "2026-08-01T10:00:00Z",
                            "parent_shas": ["parent"],
                        }
                        for index in range(5)
                    ],
                    contributors=[],
                    pull_requests=[],
                    reviews=[],
                    workflows=[],
                    file_tree={
                        "entries": [
                            {"path": ".env", "type": "blob", "size": 10}
                        ],
                        "truncated": False,
                    },
                    source_files=[
                        {
                            "path": "src/settings.py",
                            "language": "Python",
                            "content": "API_KEY = '<redacted-sensitive-value>'\n",
                        }
                    ],
                    readme_text="# Analysis test",
                    collected_at=datetime.now(timezone.utc),
                    collector_version="test",
                    coverage={},
                )
                db.add(snapshot)
                db.flush()
                repository.latest_snapshot_id = snapshot.id
                repository.status = "ready"
                db.commit()

            started = client.post(
                f"/api/v1/analysis/{repository_public_id}/start",
                headers=headers,
            )
            assert started.status_code == 200, started.text
            payload = started.json()
            assert payload["snapshot_id"] is not None
            assert payload["commit_sha"] == "a" * 40
            assert payload["contribution"]["metrics"]["total_commits"] == 5
            assert any(
                item["title"] == "Commits concentrated on one day"
                for item in payload["findings"]
            )

            result = client.get(
                f"/api/v1/analysis/{repository_public_id}/result",
                headers=headers,
            )
            assert result.status_code == 200, result.text
            assert result.json()["findings"] == payload["findings"]

            history = client.get(
                f"/api/v1/analysis/{repository_public_id}/history",
                headers=headers,
            )
            assert history.status_code == 200, history.text
            assert history.json()["items"][0]["snapshot_id"] == payload["snapshot_id"]

            with SessionLocal() as db:
                saved = (
                    db.query(Finding)
                    .filter(Finding.analysis_id == payload["analysis_id"])
                    .all()
                )
                assert saved
                assert {item.category for item in saved} == {
                    "contribution",
                    "code_quality",
                    "security",
                }
    finally:
        with SessionLocal() as db:
            user = db.query(User).filter(User.email == email).first()
            if user:
                db.query(AuditEvent).filter(
                    (AuditEvent.actor_user_id == user.user_id)
                    | (AuditEvent.resource_id == repository_public_id)
                ).delete(synchronize_session=False)
                db.delete(user)
                db.commit()
