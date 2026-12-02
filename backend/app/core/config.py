"""All settings in one place.

Values come from environment variables or the `.env` file (see .env.example).
Secrets (passwords, API keys) live ONLY in .env, which is never committed to git.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]  # .../paper-tracker/backend


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    app_name: str = "Paper Tracker"
    environment: str = "development"  # development | test | production
    debug: bool = False

    # Database. SQLite needs no setup (handy while learning).
    # With Docker / in production use PostgreSQL, e.g.
    #   postgresql+psycopg://paper:paper@localhost:5432/paper_tracker
    database_url: str = f"sqlite:///{BACKEND_DIR / 'paper_tracker.db'}"

    # Redis is used for background jobs (Phase 6). Empty = not configured yet.
    redis_url: str = ""

    # Which websites may call this API from a browser (CORS). Comma-separated.
    cors_origins: str = "http://localhost:3000"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    """Read the settings once and reuse them everywhere."""
    return Settings()
