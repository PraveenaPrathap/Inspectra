from __future__ import annotations

from enum import Enum
from functools import lru_cache
from pathlib import Path
from typing import Self

from pydantic import AliasChoices, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


SERVER_DIR = Path(__file__).resolve().parent.parent
DEFAULT_ENV_FILE = SERVER_DIR / ".env"
DEVELOPMENT_JWT_SECRET = "inspectra-development-secret-change-before-production"


class AppEnvironment(str, Enum):
    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"


class Settings(BaseSettings):
    """Validated application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=DEFAULT_ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        populate_by_name=True,
    )

    app_name: str = "Inspectra API"
    app_environment: AppEnvironment = Field(
        default=AppEnvironment.DEVELOPMENT,
        validation_alias=AliasChoices(
            "INSPECTRA_ENVIRONMENT",
            "APP_ENVIRONMENT",
        ),
    )
    inspectra_debug: bool = False
    api_v1_prefix: str = "/api/v1"

    database_url: str = Field(validation_alias="DATABASE_URL")

    jwt_secret: SecretStr = Field(
        default=SecretStr(DEVELOPMENT_JWT_SECRET),
        validation_alias="JWT_SECRET",
    )
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "inspectra-api"
    jwt_audience: str = "inspectra-client"
    access_token_expire_minutes: int = Field(default=15, ge=5, le=60)
    refresh_token_expire_days: int = Field(default=30, ge=1, le=90)
    refresh_cookie_name: str = "inspectra_refresh_token"
    refresh_cookie_secure: bool = False
    refresh_cookie_samesite: str = "lax"

    github_token: SecretStr | None = None
    github_api_url: str = "https://api.github.com"
    github_api_version: str = "2026-03-10"
    github_request_timeout_seconds: int = Field(default=15, ge=1, le=60)
    github_max_retries: int = Field(default=3, ge=0, le=10)
    github_max_retry_delay_seconds: int = Field(default=60, ge=1, le=300)
    github_max_pages: int = Field(default=3, ge=1, le=10)
    github_max_source_files: int = Field(default=30, ge=1, le=100)
    github_max_source_file_bytes: int = Field(default=100_000, ge=1_000, le=500_000)
    github_max_source_total_bytes: int = Field(default=1_000_000, ge=10_000, le=5_000_000)
    osv_api_url: str = "https://api.osv.dev/v1/querybatch"
    osv_request_timeout_seconds: int = Field(default=15, ge=1, le=60)
    osv_max_dependencies: int = Field(default=50, ge=1, le=200)

    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str | None = None
    celery_result_backend: str | None = None
    celery_task_always_eager: bool = False

    ai_enabled: bool = False
    ai_provider: str | None = None
    ai_model: str | None = None
    ai_fallback_model: str | None = "gemini-3.5-flash-lite"
    ai_api_key: SecretStr | None = None
    ai_request_timeout_seconds: int = Field(default=60, ge=5, le=300)
    ai_max_input_tokens: int = Field(default=20_000, ge=1_000)

    # Next.js normally uses port 3000, but it switches to 3001 when another
    # local dev server already occupies 3000.  Allow both local origins so a
    # harmless port fallback does not turn API calls into browser CORS errors.
    cors_allowed_origins: str = "http://localhost:3000,http://localhost:3001"

    @model_validator(mode="after")
    def validate_environment_safety(self) -> Self:
        if not self.database_url.strip():
            raise ValueError("DATABASE_URL cannot be empty")

        if self.app_environment is AppEnvironment.PRODUCTION:
            secret = self.jwt_secret.get_secret_value()
            if secret == DEVELOPMENT_JWT_SECRET:
                raise ValueError(
                    "JWT_SECRET must be explicitly configured in production"
                )
            if len(secret) < 32:
                raise ValueError(
                    "JWT_SECRET must contain at least 32 characters in production"
                )
            if self.inspectra_debug:
                raise ValueError("INSPECTRA_DEBUG must be false in production")
            if not self.refresh_cookie_secure:
                raise ValueError(
                    "REFRESH_COOKIE_SECURE must be true in production"
                )

        if self.refresh_cookie_samesite not in {"lax", "strict", "none"}:
            raise ValueError(
                "REFRESH_COOKIE_SAMESITE must be lax, strict, or none"
            )

        if self.ai_enabled:
            missing = [
                name
                for name, value in (
                    ("AI_PROVIDER", self.ai_provider),
                    ("AI_MODEL", self.ai_model),
                    ("AI_API_KEY", self.ai_api_key),
                )
                if not value
            ]
            if missing:
                raise ValueError(
                    "AI is enabled but required settings are missing: "
                    + ", ".join(missing)
                )

        return self

    @property
    def effective_celery_broker_url(self) -> str:
        return self.celery_broker_url or self.redis_url

    @property
    def effective_celery_result_backend(self) -> str:
        return self.celery_result_backend or self.redis_url

    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_allowed_origins.split(",")
            if origin.strip()
        ]

    @property
    def cors_origin_regex(self) -> str | None:
        """Permit local-network Next.js dev URLs without loosening production CORS."""
        if self.app_environment is not AppEnvironment.DEVELOPMENT:
            return None
        return (
            r"^http://(?:localhost|127\.0\.0\.1|"
            r"10\.(?:[0-9]{1,3}\.){2}[0-9]{1,3}|"
            r"192\.168\.(?:[0-9]{1,3}\.)[0-9]{1,3}|"
            r"172\.(?:1[6-9]|2[0-9]|3[0-1])\.(?:[0-9]{1,3}\.)[0-9]{1,3})"
            r"(?::[0-9]{1,5})?$"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
