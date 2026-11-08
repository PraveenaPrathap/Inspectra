import pathlib
import sys
import uuid

from fastapi.testclient import TestClient


SERVER_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(SERVER_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVER_ROOT))

from app.database import SessionLocal
from app.main import app
from app.models import AuditEvent, User


def test_administrator_can_manage_roles_and_view_operational_data():
    suffix = uuid.uuid4().hex
    admin_email = f"admin-api-{suffix}@example.com"
    developer_email = f"developer-api-{suffix}@example.com"
    try:
        with TestClient(app) as client:
            admin_registration = client.post(
                "/api/v1/auth/register",
                json={
                    "name": "Admin User",
                    "email": admin_email,
                    "password": "AdminPassword123!",
                    "password_confirmation": "AdminPassword123!",
                },
            )
            developer_registration = client.post(
                "/api/v1/auth/register",
                json={
                    "name": "Developer User",
                    "email": developer_email,
                    "password": "DeveloperPassword123!",
                    "password_confirmation": "DeveloperPassword123!",
                },
            )
            assert admin_registration.status_code == 201
            assert developer_registration.status_code == 201
            admin_headers = {"Authorization": f"Bearer {admin_registration.json()['access_token']}"}
            developer_headers = {"Authorization": f"Bearer {developer_registration.json()['access_token']}"}
            developer_id = developer_registration.json()["user"]["user_id"]
            admin_id = admin_registration.json()["user"]["user_id"]

            with SessionLocal() as db:
                db.query(User).filter(User.email == admin_email).one().role = "administrator"
                db.commit()

            overview = client.get("/api/v1/admin/overview", headers=admin_headers)
            assert overview.status_code == 200, overview.text
            assert overview.json()["users"]["administrators"] >= 1

            users = client.get("/api/v1/admin/users", headers=admin_headers)
            assert users.status_code == 200, users.text
            assert any(item["user_id"] == developer_id for item in users.json()["items"])

            updated = client.patch(
                f"/api/v1/admin/users/{developer_id}",
                json={"role": "reviewer"},
                headers=admin_headers,
            )
            assert updated.status_code == 200, updated.text
            assert updated.json()["role"] == "reviewer"

            forbidden = client.get("/api/v1/admin/overview", headers=developer_headers)
            assert forbidden.status_code == 403

            self_demote = client.patch(
                f"/api/v1/admin/users/{admin_id}",
                json={"role": "developer"},
                headers=admin_headers,
            )
            assert self_demote.status_code == 409

            audit_events = client.get("/api/v1/admin/audit-events", headers=admin_headers)
            assert audit_events.status_code == 200, audit_events.text
            assert any(item["action"] == "admin.user_update" for item in audit_events.json()["items"])
    finally:
        with SessionLocal() as db:
            users = db.query(User).filter(User.email.in_([admin_email, developer_email])).all()
            if users:
                ids = [user.user_id for user in users]
                db.query(AuditEvent).filter(AuditEvent.actor_user_id.in_(ids)).delete(synchronize_session=False)
                for user in users:
                    db.delete(user)
                db.commit()
