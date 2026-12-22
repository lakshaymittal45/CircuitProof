"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """CircuitProof runtime configuration."""

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "CircuitProof"
    app_version: str = "0.1.0"
    app_env: str = Field(default="development", alias="APP_ENV")
    app_debug: bool = Field(default=True, alias="APP_DEBUG")
    secret_key: str = Field(default="dev-only-secret-key-change-in-prod", alias="SECRET_KEY")

    database_url: str = Field(
        default="sqlite:///./circuitproof.db",
        alias="DATABASE_URL",
    )

    allowed_origins_raw: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        alias="ALLOWED_ORIGINS",
    )

    # Optional Gemini API settings (never exposed to frontend)
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-3.5-flash-lite", alias="GEMINI_MODEL")
    gemini_timeout_seconds: float = 30.0
    gemini_max_retries: int = 2

    google_oauth_client_id: str = Field(default="", alias="GOOGLE_OAUTH_CLIENT_ID")
    firebase_project_id: str = Field(default="circuitproof", alias="FIREBASE_PROJECT_ID")
    firebase_service_account_path: str = Field(
        default="", alias="FIREBASE_SERVICE_ACCOUNT_PATH"
    )
    firebase_check_revoked_tokens: bool = Field(
        default=False, alias="FIREBASE_CHECK_REVOKED_TOKENS"
    )

    twilio_account_sid: str = Field(default="", alias="TWILIO_ACCOUNT_SID")
    twilio_auth_token: str = Field(default="", alias="TWILIO_AUTH_TOKEN")
    twilio_verify_service_sid: str = Field(default="", alias="TWILIO_VERIFY_SERVICE_SID")

    # Safety & request limits
    max_upload_bytes: int = 10 * 1024 * 1024  # 10 MB
    upload_dir: str = Field(default="uploads", alias="UPLOAD_DIR")
    auth_rate_limit_per_minute: int = Field(default=10, alias="AUTH_RATE_LIMIT_PER_MINUTE", ge=1, le=120)

    @property
    def allowed_origins(self) -> List[str]:
        return [o.strip() for o in self.allowed_origins_raw.split(",") if o.strip()]

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key.strip())

    def validate_production(self) -> None:
        """Fail fast on unsafe production defaults."""
        if self.app_env.lower() == "production":
            if self.app_debug:
                raise ValueError("APP_DEBUG must be false in production.")
            if len(self.secret_key) < 32 or self.secret_key.startswith("dev-only") or self.secret_key.startswith("change-this"):
                raise ValueError("SECRET_KEY must be a unique value of at least 32 characters in production.")
            if not self.allowed_origins:
                raise ValueError("ALLOWED_ORIGINS must contain an explicit production origin.")


@lru_cache
def get_settings() -> Settings:
    return Settings()
