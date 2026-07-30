from types import SimpleNamespace
from unittest.mock import Mock

from passlib.context import CryptContext

from services.auth_service import verify_and_upgrade_password


def test_legacy_pbkdf2_password_is_upgraded_to_argon2():
    legacy_context = CryptContext(schemes=["pbkdf2_sha256"])
    user = SimpleNamespace(
        password_hash=legacy_context.hash("LegacyPassword123!"),
        password_changed_at=None,
    )
    db = Mock()

    assert (
        verify_and_upgrade_password(
            db,
            user,
            "LegacyPassword123!",
        )
        is True
    )
    assert user.password_hash.startswith("$argon2")
    assert user.password_changed_at is None
    db.flush.assert_called_once()
