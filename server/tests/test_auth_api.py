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


@pytest.fixture
def auth_user():
    email = f"auth-test-{uuid.uuid4().hex}@example.com"
    public_id = None
    internal_id = None
    try:
        yield {
            "email": email,
            "password": "InitialPassword123!",
            "new_password": "ChangedPassword456!",
            "set_ids": lambda user_public_id, user_internal_id: None,
        }
    finally:
        with SessionLocal() as db:
            user = db.query(User).filter(User.email == email).first()
            if user:
                public_id = str(user.public_id)
                internal_id = user.user_id
                db.query(AuditEvent).filter(
                    (AuditEvent.actor_user_id == internal_id)
                    | (AuditEvent.resource_id == public_id)
                ).delete(synchronize_session=False)
                db.delete(user)
                db.commit()


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_common_registration_and_pending_hr_access_request():
    suffix = uuid.uuid4().hex
    reviewer_email = f"reviewer-signup-{suffix}@example.com"
    administrator_email = f"administrator-signup-{suffix}@example.com"
    try:
        with TestClient(app) as client:
            common_user = client.post(
                "/api/v1/auth/register",
                json={
                    "name": "Common User",
                    "email": reviewer_email,
                    "password": "ReviewerSignup123!",
                    "password_confirmation": "ReviewerSignup123!",
                },
            )
            assert common_user.status_code == 201, common_user.text
            assert common_user.json()["user"]["role"] == "developer"

            hr_request = client.post(
                "/api/v1/auth/hr-request",
                json={
                    "name": "Pending HR",
                    "email": administrator_email,
                    "password": "AdministratorSignup123!",
                    "password_confirmation": "AdministratorSignup123!",
                },
            )
            assert hr_request.status_code == 201, hr_request.text
            with SessionLocal() as db:
                pending_hr = db.query(User).filter(User.email == administrator_email).one()
                assert pending_hr.role == "reviewer"
                assert pending_hr.status == "pending"
    finally:
        with SessionLocal() as db:
            users = db.query(User).filter(User.email.in_([reviewer_email, administrator_email])).all()
            if users:
                ids = [user.user_id for user in users]
                db.query(AuditEvent).filter(AuditEvent.actor_user_id.in_(ids)).delete(synchronize_session=False)
                for user in users:
                    db.delete(user)
                db.commit()


def test_registration_session_rotation_profile_password_and_logout(auth_user):
    with TestClient(app) as client:
        registration = client.post(
            "/api/v1/auth/register",
            json={
                "name": "Auth Test User",
                "email": auth_user["email"].upper(),
                "password": auth_user["password"],
                "password_confirmation": auth_user["password"],
            },
        )
        assert registration.status_code == 201, registration.text
        registered = registration.json()
        uuid.UUID(registered["user"]["user_id"])
        assert registered["user"]["email"] == auth_user["email"]
        assert registered["user"]["role"] == "developer"
        assert registered["expires_in"] == 900
        first_access_token = registered["access_token"]
        first_refresh_token = client.cookies.get("inspectra_refresh_token")
        assert first_refresh_token

        with SessionLocal() as db:
            user = (
                db.query(User)
                .filter(User.email == auth_user["email"])
                .one()
            )
            assert user.password_hash.startswith("$argon2")

        profile = client.get(
            "/api/v1/users/me",
            headers=bearer(first_access_token),
        )
        assert profile.status_code == 200

        profile_update = client.patch(
            "/api/v1/users/me",
            json={
                "name": "Updated Auth User",
                "github_username": "inspectra-test-user",
            },
            headers=bearer(first_access_token),
        )
        assert profile_update.status_code == 200
        assert (
            profile_update.json()["github_identity_status"]
            == "self_declared_unverified"
        )

        refresh = client.post("/api/v1/auth/refresh")
        assert refresh.status_code == 200, refresh.text
        rotated_access_token = refresh.json()["access_token"]
        rotated_refresh_token = client.cookies.get("inspectra_refresh_token")
        assert rotated_refresh_token != first_refresh_token

        reused_refresh = client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": first_refresh_token},
        )
        assert reused_refresh.status_code == 401

        login = client.post(
            "/api/v1/auth/login",
            data={
                "username": auth_user["email"],
                "password": auth_user["password"],
            },
        )
        assert login.status_code == 200, login.text
        second_access_token = login.json()["access_token"]

        sessions = client.get(
            "/api/v1/users/me/sessions",
            headers=bearer(second_access_token),
        )
        assert sessions.status_code == 200
        assert len(sessions.json()) == 2

        password_change = client.put(
            "/api/v1/users/me/password",
            json={
                "current_password": auth_user["password"],
                "new_password": auth_user["new_password"],
                "new_password_confirmation": auth_user["new_password"],
            },
            headers=bearer(second_access_token),
        )
        assert password_change.status_code == 204

        revoked_first_session = client.get(
            "/api/v1/users/me",
            headers=bearer(rotated_access_token),
        )
        assert revoked_first_session.status_code == 401

        logout = client.post(
            "/api/v1/auth/logout",
            headers=bearer(second_access_token),
        )
        assert logout.status_code == 204

        revoked_current_session = client.get(
            "/api/v1/users/me",
            headers=bearer(second_access_token),
        )
        assert revoked_current_session.status_code == 401

        relogin = client.post(
            "/api/v1/auth/login",
            data={
                "username": auth_user["email"],
                "password": auth_user["new_password"],
            },
        )
        assert relogin.status_code == 200
        third_access_token = relogin.json()["access_token"]

        logout_all = client.post(
            "/api/v1/auth/logout-all",
            headers=bearer(third_access_token),
        )
        assert logout_all.status_code == 204
        assert (
            client.get(
                "/api/v1/users/me",
                headers=bearer(third_access_token),
            ).status_code
            == 401
        )

        final_login = client.post(
            "/api/v1/auth/login",
            data={
                "username": auth_user["email"],
                "password": auth_user["new_password"],
            },
        )
        assert final_login.status_code == 200
        final_access_token = final_login.json()["access_token"]

        with SessionLocal() as db:
            user = (
                db.query(User)
                .filter(User.email == auth_user["email"])
                .one()
            )
            user.status = "inactive"
            db.commit()

        inactive_login = client.post(
            "/api/v1/auth/login",
            data={
                "username": auth_user["email"],
                "password": auth_user["new_password"],
            },
        )
        assert inactive_login.status_code == 401
        assert (
            client.get(
                "/api/v1/users/me",
                headers=bearer(final_access_token),
            ).status_code
            == 401
        )

        with SessionLocal() as db:
            user = (
                db.query(User)
                .filter(User.email == auth_user["email"])
                .one()
            )
            actions = {
                event.action
                for event in db.query(AuditEvent)
                .filter(AuditEvent.actor_user_id == user.user_id)
                .all()
            }
            assert {
                "user.register",
                "auth.login",
                "auth.refresh",
                "user.profile_update",
                "user.password_change",
                "auth.logout",
                "auth.logout_all",
            }.issubset(actions)
