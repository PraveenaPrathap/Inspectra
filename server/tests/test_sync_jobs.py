import pathlib
import sys
import uuid

from fastapi.testclient import TestClient


SERVER_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(SERVER_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVER_ROOT))

from app.database import SessionLocal
from app.main import app
from app.models import AuditEvent, Job, Repository, RepositorySnapshot, User
from services.auth_service import get_password_hash
from services.github_client import CollectedRepository
from tasks.sync_tasks import run_repository_sync


class FakeGitHubClient:
    def __init__(self, collected):
        self.collected = collected

    def collect_repository(self, owner, repository):
        assert owner
        assert repository
        return self.collected


def collected_repository():
    return CollectedRepository(
        github_repository_id=987654,
        owner="octo",
        name="sync-repo",
        canonical_url="https://github.com/octo/sync-repo",
        visibility="public",
        default_branch="main",
        primary_language="Python",
        commit_sha="c" * 40,
        metadata={"description": "Synchronized repository"},
        languages={"Python": 500},
        branches=[
            {
                "name": "main",
                "commit_sha": "c" * 40,
                "protected": True,
            }
        ],
        commits=[{"sha": "c" * 40, "message": "Commit"}],
        contributors=[{"login": "octo", "contributions": 1}],
        pull_requests=[],
        reviews=[],
        workflows=[],
        file_tree={"truncated": False, "entries": []},
        source_files=[],
        readme_text="# Sync repository",
        coverage={"tree_truncated": False},
    )


def test_sync_job_persists_immutable_snapshot_idempotently():
    email = f"sync-task-{uuid.uuid4().hex}@example.com"
    repository_public_id = None
    try:
        with SessionLocal() as db:
            user = User(
                name="Sync Task User",
                email=email,
                password_hash=get_password_hash("SyncPassword123!"),
                role="developer",
            )
            repository = Repository(
                owner=user,
                repository_url="https://github.com/octo/sync-repo",
                canonical_key=f"octo/sync-repo-{uuid.uuid4().hex}",
                repository_name="sync-repo",
                owner_name="octo",
                status="submitted",
            )
            db.add_all([user, repository])
            db.flush()
            repository_public_id = str(repository.public_id)
            first_job = Job(
                job_type="repository_sync",
                status="queued",
                requested_by_user_id=user.user_id,
                repository_id=repository.repository_id,
                idempotency_key=f"sync-test-{uuid.uuid4()}",
            )
            db.add(first_job)
            db.commit()
            first_job_id = first_job.id

        run_repository_sync(
            first_job_id,
            github_client=FakeGitHubClient(collected_repository()),
        )

        with SessionLocal() as db:
            repository = (
                db.query(Repository)
                .filter(Repository.public_id == repository_public_id)
                .one()
            )
            first_job = db.query(Job).filter(Job.id == first_job_id).one()
            assert repository.status == "ready"
            assert repository.latest_snapshot_id is not None
            assert first_job.status == "completed"
            assert first_job.progress_percent == 100
            assert (
                db.query(RepositorySnapshot)
                .filter(
                    RepositorySnapshot.repository_id
                    == repository.repository_id
                )
                .count()
                == 1
            )

            second_job = Job(
                job_type="repository_sync",
                status="queued",
                requested_by_user_id=repository.user_id,
                repository_id=repository.repository_id,
                idempotency_key=f"sync-test-{uuid.uuid4()}",
            )
            db.add(second_job)
            db.commit()
            second_job_id = second_job.id

        run_repository_sync(
            second_job_id,
            github_client=FakeGitHubClient(collected_repository()),
        )

        with SessionLocal() as db:
            repository = (
                db.query(Repository)
                .filter(Repository.public_id == repository_public_id)
                .one()
            )
            assert (
                db.query(RepositorySnapshot)
                .filter(
                    RepositorySnapshot.repository_id
                    == repository.repository_id
                )
                .count()
                == 1
            )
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


def test_sync_endpoint_creates_durable_job_without_calling_github(
    monkeypatch,
):
    email = f"sync-api-{uuid.uuid4().hex}@example.com"
    password = "SyncEndpointPassword123!"
    repository_public_id = None

    class AsyncResult:
        id = "test-celery-task-id"

    monkeypatch.setattr(
        "routes.github_routes.sync_repository_task.delay",
        lambda _: AsyncResult(),
    )

    try:
        with TestClient(app) as client:
            registration = client.post(
                "/api/v1/auth/register",
                json={
                    "name": "Sync API User",
                    "email": email,
                    "password": password,
                    "password_confirmation": password,
                },
            )
            token = registration.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}
            created = client.post(
                "/api/v1/repositories",
                json={
                    "github_url": "https://github.com/octo/sync-api-repo"
                },
                headers=headers,
            )
            repository_public_id = created.json()["repository_id"]

            queued = client.post(
                f"/api/v1/repositories/{repository_public_id}/sync",
                headers={**headers, "Idempotency-Key": "sync-once"},
            )
            assert queued.status_code == 202, queued.text
            assert queued.json()["status"] == "queued"
            assert queued.json()["resource_id"] == repository_public_id

            repeated = client.post(
                f"/api/v1/repositories/{repository_public_id}/sync",
                headers={**headers, "Idempotency-Key": "sync-once"},
            )
            assert repeated.status_code == 202
            assert repeated.json()["job_id"] == queued.json()["job_id"]

            status_response = client.get(
                f"/api/v1/repositories/{repository_public_id}/sync-status",
                headers=headers,
            )
            assert status_response.status_code == 200
            assert status_response.json()["stage"] == "queued"

            job_response = client.get(
                f"/api/v1/jobs/{queued.json()['job_id']}",
                headers=headers,
            )
            assert job_response.status_code == 200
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
