import pathlib
import sys

import pytest
from pydantic import ValidationError


SERVER_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(SERVER_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVER_ROOT))

from app.config import DEVELOPMENT_JWT_SECRET, AppEnvironment, Settings


def make_settings(**overrides):
    values = {
        "database_url": "postgresql://inspectra:test@localhost/inspectra_test",
        "_env_file": None,
    }
    values.update(overrides)
    return Settings(**values)


def test_development_settings_have_safe_operational_defaults():
    settings = make_settings()

    assert settings.app_environment is AppEnvironment.DEVELOPMENT
    assert settings.access_token_expire_minutes == 15
    assert settings.effective_celery_broker_url == settings.redis_url
    assert settings.cors_origins == ["http://localhost:3000", "http://localhost:3001"]


def test_production_rejects_development_jwt_secret():
    with pytest.raises(
        ValidationError,
        match="JWT_SECRET must be explicitly configured in production",
    ):
        make_settings(app_environment="production")


def test_production_accepts_explicit_secret_and_rejects_debug():
    production_secret = "a-production-only-secret-with-more-than-32-characters"

    settings = make_settings(
        app_environment="production",
        jwt_secret=production_secret,
        refresh_cookie_secure=True,
    )
    assert settings.app_environment is AppEnvironment.PRODUCTION

    with pytest.raises(ValidationError, match="INSPECTRA_DEBUG must be false"):
        make_settings(
            app_environment="production",
            jwt_secret=production_secret,
            refresh_cookie_secure=True,
            inspectra_debug=True,
        )


def test_ai_requires_provider_model_and_key_when_enabled():
    with pytest.raises(ValidationError, match="AI_PROVIDER"):
        make_settings(ai_enabled=True)

    settings = make_settings(
        ai_enabled=True,
        ai_provider="example-provider",
        ai_model="example-model",
        ai_api_key="example-test-key",
    )
    assert settings.ai_enabled is True


def test_cors_origins_are_normalized():
    settings = make_settings(
        cors_allowed_origins="http://localhost:3000, https://inspectra.example ",
    )

    assert settings.cors_origins == [
        "http://localhost:3000",
        "https://inspectra.example",
    ]


def test_development_allows_local_network_frontends():
    settings = make_settings(app_environment="development")

    assert settings.cors_origin_regex is not None
    assert "10\\." in settings.cors_origin_regex


def test_production_does_not_enable_local_network_cors_regex():
    settings = make_settings(
        app_environment="production",
        jwt_secret="a-very-long-production-secret-that-is-not-the-default",
        refresh_cookie_secure=True,
    )

    assert settings.cors_origin_regex is None


def test_development_secret_constant_is_not_accepted_in_production():
    with pytest.raises(ValidationError):
        make_settings(
            app_environment="production",
            jwt_secret=DEVELOPMENT_JWT_SECRET,
        )
