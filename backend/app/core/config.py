from functools import lru_cache
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["development", "testing", "staging", "production"]


def normalize_async_database_url(url: str) -> str:
    """Normalize standard Postgres URLs (e.g. Neon) for SQLAlchemy + asyncpg."""
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        cleaned = "postgresql+asyncpg://" + cleaned[len("postgres://") :]
    elif cleaned.startswith("postgresql://"):
        cleaned = "postgresql+asyncpg://" + cleaned[len("postgresql://") :]

    if cleaned.startswith("postgresql+asyncpg://") and "?" in cleaned:
        parts = urlsplit(cleaned)
        new_query: list[tuple[str, str]] = []
        for k, v in parse_qsl(parts.query, keep_blank_values=True):
            if k == "sslmode":
                new_query.append(("ssl", v))
            elif k == "channel_binding":
                # asyncpg rejects psycopg's channel_binding query param.
                continue
            else:
                new_query.append((k, v))
        cleaned = urlunsplit(
            (parts.scheme, parts.netloc, parts.path, urlencode(new_query), parts.fragment)
        )
    return cleaned


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "ScoutRadar"
    app_env: Environment = "development"
    debug: bool = False
    log_level: str = "INFO"

    # Database
    database_url: str = "postgresql+asyncpg://khushal@localhost:5432/scoutradar"
    test_database_url: str = "postgresql+asyncpg://khushal@localhost:5432/scoutradar_test"
    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_max_overflow: int = Field(default=10, ge=0, le=50)
    db_echo: bool = False

    # Authentication & Security
    jwt_secret_key: str = "dev-insecure-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = Field(default=60, ge=5, le=1440)
    frontend_url: str = "http://localhost:5173"

    # OAuth (Google & GitHub)
    oauth_redirect_base_url: str = "http://localhost:8000"
    oauth_state_expire_minutes: int = Field(default=10, ge=2, le=30)
    google_client_id: str = ""
    google_client_secret: str = ""
    github_client_id: str = ""
    github_client_secret: str = ""

    # Email & OTP Verification (free via console dev log, Brevo HTTPS API, or SMTP)
    email_provider: Literal["console", "brevo", "smtp"] = "console"
    email_from: str = "noreply@scoutradar.local"
    email_from_name: str = "ScoutRadar"
    brevo_api_key: str = ""
    smtp_host: str = ""
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True
    email_otp_expire_minutes: int = Field(default=10, ge=1, le=60)
    email_otp_max_attempts: int = Field(default=5, ge=1, le=10)
    email_otp_resend_cooldown_seconds: int = Field(default=60, ge=10, le=600)

    # CORS (comma-separated string in env)
    cors_origins: str = "http://localhost:5173"

    # Rate Limiting (in-memory sliding window for single-instance deployment)
    rate_limit_enabled: bool = True
    rate_limit_requests_per_minute: int = Field(default=120, ge=10, le=10000)
    rate_limit_auth_per_minute: int = Field(default=20, ge=5, le=1000)
    rate_limit_ai_per_minute: int = Field(default=15, ge=2, le=500)

    # Monitoring Worker defaults (used in Phase 3)
    # Set EMBEDDED_WORKER=true ONLY on single-container free-tier hosting (e.g. Render Free).
    embedded_worker: bool = False
    worker_id: str = "worker-1"
    worker_poll_interval_seconds: int = Field(default=5, ge=1, le=60)
    worker_batch_size: int = Field(default=20, ge=1, le=200)
    worker_concurrency: int = Field(default=10, ge=1, le=100)
    worker_lease_seconds: int = Field(default=60, ge=15, le=600)
    default_check_interval_seconds: int = Field(default=60, ge=30, le=3600)
    default_timeout_seconds: int = Field(default=10, ge=1, le=30)
    default_failure_threshold: int = Field(default=3, ge=1, le=20)
    default_recovery_threshold: int = Field(default=2, ge=1, le=20)
    allow_private_network_targets: bool = False

    # AI Incident Intelligence (Phase 7 — Multi-LLM)
    ai_default_provider: str = "mock"
    ai_default_model: str | None = None
    ai_embedding_provider: str = "local"
    ai_embedding_model: str | None = None
    ai_request_timeout_seconds: int = Field(default=30, ge=5, le=120)

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_embedding_model: str = "text-embedding-004"

    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"

    anthropic_api_key: str = ""
    anthropic_model: str = "claude-3-5-sonnet-latest"

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1"
    ollama_embedding_model: str = "nomic-embed-text"

    @field_validator("database_url", "test_database_url")
    @classmethod
    def normalize_db_urls(cls, value: str) -> str:
        return normalize_async_database_url(value)

    @field_validator("log_level")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        level = value.upper()
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if level not in allowed:
            raise ValueError(f"log_level must be one of {sorted(allowed)}")
        return level

    @model_validator(mode="after")
    def validate_production_safety(self) -> "Settings":
        if self.app_env in ("staging", "production"):
            insecure_prefixes = ("replace-", "dev-insecure")
            if len(self.jwt_secret_key) < 32 or self.jwt_secret_key.startswith(insecure_prefixes):
                raise ValueError(
                    "JWT_SECRET_KEY must be at least 32 random characters in staging/production"
                )
        if self.app_env == "production" and self.allow_private_network_targets:
            raise ValueError("ALLOW_PRIVATE_NETWORK_TARGETS must be false in production")
        if self.app_env == "production" and self.debug:
            raise ValueError("DEBUG must be false in production")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
