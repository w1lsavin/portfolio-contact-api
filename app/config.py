"""Application configuration loaded from environment variables."""

from enum import Enum
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class EmailBackend(str, Enum):
    """Which EmailService implementation to use."""

    FILE = "file"
    SMTP = "smtp"


class Settings(BaseSettings):
    """Central application settings, populated from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # General
    app_name: str = "Portfolio Contact API"
    environment: str = Field(default="development")
    secret_key: str = Field(default="change-me-in-production")

    # OpenAI
    openai_api_key: str | None = Field(default=None)
    openai_model: str = Field(default="gpt-4o-mini")
    openai_timeout_seconds: float = Field(default=10.0)

    # Email
    email_backend: EmailBackend = Field(default=EmailBackend.FILE)
    owner_email: str = Field(default="owner@example.com")
    smtp_host: str = Field(default="localhost")
    smtp_port: int = Field(default=587)
    smtp_username: str | None = Field(default=None)
    smtp_password: str | None = Field(default=None)
    smtp_use_tls: bool = Field(default=True)

    # Rate limiting
    rate_limit_requests: int = Field(default=5)
    rate_limit_window_seconds: int = Field(default=60)

    # CORS - comma-separated list of allowed origins, e.g. "https://mysite.com,https://www.mysite.com"
    cors_allowed_origins: str = Field(default="*")

    # Storage paths
    data_dir: Path = Field(default=BASE_DIR / "data")
    logs_dir: Path = Field(default=BASE_DIR / "logs")

    @property
    def contacts_file(self) -> Path:
        return self.data_dir / "contacts.json"

    @property
    def metrics_file(self) -> Path:
        return self.data_dir / "metrics.json"

    @property
    def emails_dir(self) -> Path:
        return self.data_dir / "emails"

    @property
    def cors_origins_list(self) -> list[str]:
        """Parsed, whitespace-trimmed list of allowed CORS origins."""
        return [origin.strip() for origin in self.cors_allowed_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance so env is parsed only once."""
    return Settings()
