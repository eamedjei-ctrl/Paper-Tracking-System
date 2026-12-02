"""Settings read from environment variables (or backend/.env)."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    # Database. SQLite needs no setup; for PostgreSQL use e.g.
    #   postgresql+psycopg://user:password@localhost:5432/papertrail
    database_url: str = f"sqlite:///{BACKEND_DIR / 'papertrail.db'}"

    # Login tokens. CHANGE THIS before going live (any long random string).
    jwt_secret: str = "dev-only-change-me"
    token_days: int = 7

    # Where uploaded PDFs are kept
    upload_dir: Path = BACKEND_DIR / "uploads"

    # App
    app_url: str = "http://localhost:3000"  # the frontend, for CORS and links
    api_url: str = "http://localhost:8000"  # this server, for PDF links
    cors_origins: str = "http://localhost:3002"  # extra comma-separated origins (the admin app)
    crossref_mailto: str = ""
    premium_storage_gb: float = 20

    # Stripe (optional; upgrades stay off until all three are set)
    stripe_secret_key: str = ""
    stripe_premium_price_id: str = ""
    stripe_webhook_secret: str = ""

    @property
    def stripe_configured(self) -> bool:
        return bool(self.stripe_secret_key and self.stripe_premium_price_id and self.stripe_webhook_secret)

    @property
    def allowed_origins(self) -> list[str]:
        return [self.app_url, *[o.strip() for o in self.cors_origins.split(",") if o.strip()]]


@lru_cache
def get_settings() -> Settings:
    return Settings()
