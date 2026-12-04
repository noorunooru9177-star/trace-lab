"""Application configuration loaded securely from environment variables."""

from functools import lru_cache
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Runtime settings for TraceLab backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "TraceLab"
    app_tagline: str = "Every Experiment, Repeatable."
    environment: str = Field(default="development")
    log_level: str = Field(default="INFO")

    # Gemini API Configuration
    gemini_api_key: str = Field(default="")
    gemini_model: str = Field(default="gemini-4-hydrogen")
    gemini_timeout_seconds: float = Field(default=60.0)

    # Database Configuration
    database_url: str = Field(default="sqlite:///./tracelab.db")

    # Storage paths
    reports_dir: Path = Field(default=BASE_DIR / "reports")

    # Server Configuration
    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8000)

    @property
    def is_gemini_configured(self) -> bool:
        """Check whether a non-placeholder Gemini API key is configured."""
        key = (self.gemini_api_key or "").strip()
        if not key:
            return False
        placeholders = {
            "YOUR_GEMINI_API_KEY",
            "MY_GEMINI_API_KEY",
            "REPLACE_ME",
            "CHANGEME",
        }
        return key.upper() not in placeholders

    def ensure_directories(self) -> None:
        """Ensure required runtime directories exist."""
        self.reports_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    settings = Settings()
    settings.ensure_directories()
    return settings
