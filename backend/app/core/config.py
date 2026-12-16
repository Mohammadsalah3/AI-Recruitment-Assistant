from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SECRET_KEY = "dev-secret-key-change-in-production"
_LOCAL_ENVIRONMENTS = {"development", "dev", "local", "test"}
_MIN_SECRET_KEY_LENGTH = 32


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    PROJECT_NAME: str = "AI Recruitment Assistant"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"

    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@db:5432/recruitment_assistant"

    BACKEND_CORS_ORIGINS: list[str] = ["http://localhost:3000"]

    # "fake" swaps in a deterministic, offline AI stand-in for end-to-end tests
    # (app/services/fake_llm_service.py). Refused outside development/test.
    LLM_PROVIDER: Literal["anthropic", "fake"] = "anthropic"

    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_MODEL: str = "claude-sonnet-5"

    # Per-request timeout (seconds) and SDK-level retries for both LLM providers. The SDK defaults
    # (10 minutes, 2 retries) would let one stuck call hold a request or worker for half an hour.
    LLM_TIMEOUT_SECONDS: float = 60.0
    LLM_MAX_RETRIES: int = 2

    # Background screening worker (app/worker.py).
    SCREENING_AI_CONCURRENCY: int = 4
    SCREENING_STALE_AFTER_SECONDS: int = 15 * 60
    SCREENING_MAX_ATTEMPTS: int = 3
    WORKER_POLL_SECONDS: float = 2.0

    OPENAI_API_KEY: str = ""
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"

    SECRET_KEY: str = DEFAULT_SECRET_KEY
    JWT_ALGORITHM: str = "HS256"
    # Short-lived access token; the browser renews it silently with the refresh token.
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14
    # Two tabs refreshing at the same moment both send the same refresh token. A second use within
    # this window is treated as that race, not as token theft.
    REFRESH_REUSE_GRACE_SECONDS: int = 30

    # Auth cookies. Secure defaults to on everywhere except local development (plain http).
    COOKIE_SECURE: bool | None = None
    # "lax" works when the frontend and API share a site (e.g. app.example.com + api.example.com).
    # Use "none" only if they are on different sites; it requires Secure.
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"
    COOKIE_DOMAIN: str | None = None

    # Simple per-process rate limits (see app/api/rate_limit.py).
    RATE_LIMIT_ENABLED: bool = True

    @model_validator(mode="after")
    def _require_real_secret_outside_local(self) -> "Settings":
        # Anyone who knows the default key can forge a token for any user, so refuse to start
        # anywhere but a local environment without a real one.
        if not self.is_local and (
            self.SECRET_KEY == DEFAULT_SECRET_KEY or len(self.SECRET_KEY) < _MIN_SECRET_KEY_LENGTH
        ):
            raise ValueError(
                f"SECRET_KEY must be set to a random value of at least {_MIN_SECRET_KEY_LENGTH} characters "
                f"when ENVIRONMENT={self.ENVIRONMENT!r}. Generate one with: "
                "python -c \"import secrets; print(secrets.token_urlsafe(48))\""
            )
        if self.LLM_PROVIDER == "fake" and not self.is_local:
            raise ValueError("LLM_PROVIDER=fake is only for development and tests.")
        if self.COOKIE_SAMESITE == "none" and not self.cookie_secure:
            raise ValueError("COOKIE_SAMESITE=none requires secure cookies (COOKIE_SECURE=true).")
        return self

    @property
    def is_local(self) -> bool:
        return self.ENVIRONMENT.lower() in _LOCAL_ENVIRONMENTS

    @property
    def cookie_secure(self) -> bool:
        return self.COOKIE_SECURE if self.COOKIE_SECURE is not None else not self.is_local


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
