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
from app.models import AuditEvent, Finding, Report, Repository, RepositorySnapshot, User


def test_contribution_findings_are_saved_and_returned():
    email = f"analysis-api-{uuid.uuid4().hex}@example.com"
    reviewer_email = f"reviewer-api-{uuid.uuid4().hex}@example.com"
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

            comparison = client.post(
                f"/api/v1/analysis/{repository_public_id}/explanation",
                json={
                    "explanation": "This Python project uses environment configuration. It is perfectly secure."
                },
                headers=headers,
            )
            assert comparison.status_code == 200, comparison.text
            comparison_payload = comparison.json()
            assert comparison_payload["snapshot_id"] == payload["snapshot_id"]
            assert comparison_payload["commit_sha"] == "a" * 40
            assert len(comparison_payload["results"]) == 2
            assert comparison_payload["results"][1]["status"] == "cannot_verify"

            explanation_history = client.get(
                f"/api/v1/analysis/{repository_public_id}/explanations",
                headers=headers,
            )
            assert explanation_history.status_code == 200, explanation_history.text
            assert explanation_history.json()["items"][0]["comparison_id"] == comparison_payload["comparison_id"]

            report = client.post(
                f"/api/v1/reports/{repository_public_id}/generate",
                headers=headers,
            )
            assert report.status_code == 200, report.text
            report_payload = report.json()
            assert report_payload["analysis_id"] == payload["analysis_id"]
            assert report_payload["content"]["evidence"]["commit_sha"] == "a" * 40
            assert report_payload["content"]["explanation_comparison"] is not None

            reviewer_registration = client.post(
                "/api/v1/auth/register",
                json={
                    "name": "Report Reviewer",
                    "email": reviewer_email,
                    "password": "ReviewerPassword123!",
                    "password_confirmation": "ReviewerPassword123!",
                },
            )
            assert reviewer_registration.status_code == 201, reviewer_registration.text
            with SessionLocal() as db:
                reviewer = db.query(User).filter(User.email == reviewer_email).one()
                reviewer.role = "reviewer"
                db.commit()
            reviewer_headers = {
                "Authorization": f"Bearer {reviewer_registration.json()['access_token']}"
            }
            submitted = client.post(
                f"/api/v1/reports/{repository_public_id}/submit",
                json={"reviewer_id": reviewer_registration.json()["user"]["user_id"]},
                headers=headers,
            )
            assert submitted.status_code == 200, submitted.text
            assert submitted.json()["status"] == "submitted"

            review_queue = client.get("/api/v1/reviews/queue", headers=reviewer_headers)
            assert review_queue.status_code == 200, review_queue.text
            assert review_queue.json()["items"][0]["report_id"] == report_payload["report_id"]

            decision = client.post(
                f"/api/v1/reviews/{report_payload['report_id']}/decision",
                json={"decision": "approved", "comment": "Evidence and report reviewed."},
                headers=reviewer_headers,
            )
            assert decision.status_code == 200, decision.text
            assert decision.json()["status"] == "approved"
            assert decision.json()["reviewed_by"] == "Report Reviewer"

            report_history = client.get(
                f"/api/v1/reports/{repository_public_id}/history",
                headers=headers,
            )
            assert report_history.status_code == 200, report_history.text
            assert report_history.json()["items"][0]["report_id"] == report_payload["report_id"]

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
                assert db.query(Report).filter(Report.report_id == report_payload["report_id"]).one()
    finally:
        with SessionLocal() as db:
            reviewer = db.query(User).filter(User.email == reviewer_email).first()
            if reviewer:
                db.delete(reviewer)
            user = db.query(User).filter(User.email == email).first()
            if user:
                db.query(AuditEvent).filter(
                    (AuditEvent.actor_user_id == user.user_id)
                    | (AuditEvent.resource_id == repository_public_id)
                ).delete(synchronize_session=False)
                db.delete(user)
                db.commit()
