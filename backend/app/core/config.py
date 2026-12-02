"""All settings in one place.

Values come from environment variables or the `.env` file (see .env.example).
Secrets (passwords, API keys) live ONLY in .env, which is never committed to git.
"""

from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]  # .../paper-tracker/backend

# Only for development. The app refuses to start in production with this value.
DEV_JWT_SECRET = "dev-only-insecure-secret-change-me"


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

    # Address of the frontend; used to build links in invitation / password-reset messages.
    frontend_url: str = "http://localhost:3000"

    # --- Login tokens (Phase 2) ---
    # JWT_SECRET signs access tokens. Anyone who knows it can forge logins, so in production
    # set a long random value in .env:  python -c "import secrets; print(secrets.token_urlsafe(48))"
    jwt_secret: str = DEV_JWT_SECRET
    access_token_minutes: int = 15  # short-lived "entry pass" sent with every request
    refresh_token_days: int = 7  # longer-lived token used only to get a new access token
    trial_days: int = 14  # free trial length for new organizations
    invitation_days: int = 7  # how long an invitation link stays valid
    password_reset_minutes: int = 60  # how long a password-reset link stays valid
    bcrypt_rounds: int = 12  # higher = slower to crack (and slower to check); tests use 4

    # --- Rate limits (protect login/signup from password-guessing bots) ---
    # Format: "<count>/<period>", e.g. "10/minute". RATE_LIMIT_ENABLED=false turns them off.
    rate_limit_enabled: bool = True
    rate_limit_login: str = "5/minute"
    rate_limit_signup: str = "5/minute"
    rate_limit_forgot_password: str = "5/minute"
    rate_limit_public_track: str = "20/minute"

    # --- Refresh-token cookies for the website (see app/core/auth_cookies.py) ---
    refresh_cookie_name: str = "pt_refresh"
    csrf_cookie_name: str = "pt_csrf"
    # Secure = only sent over https. Always on in production; off by default in development
    # because http://localhost isn't https.
    cookie_secure: bool = False  # public tracking page, per IP address

    # --- Phase 5: file storage, QR codes, public tracking ---
    # Where uploaded files go: "local" (a folder on this computer) or "s3" (Amazon S3 / Cloudflare R2).
    storage_backend: str = "local"
    upload_dir: str = str(BACKEND_DIR / "uploads")  # for "local"
    max_upload_mb: int = 10  # biggest attachment allowed
    download_url_seconds: int = 300  # download links stop working after 5 minutes
    # For "s3": R2 example endpoint https://<account>.r2.cloudflarestorage.com
    s3_endpoint_url: str = ""
    s3_bucket: str = ""
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""
    s3_region: str = "auto"
    # The address of the PUBLIC frontend, put inside QR codes: <PUBLIC_APP_URL>/track/<number>.
    # To scan with a phone during development, use your computer's Wi-Fi IP (see README).
    public_app_url: str = "http://localhost:3000"

    @model_validator(mode="after")
    def _refuse_dev_secret_in_production(self) -> "Settings":
        if self.environment == "production" and self.jwt_secret == DEV_JWT_SECRET:
            raise ValueError("JWT_SECRET must be set to a long random value in production")
        if "*" in self.cors_origins:
            # We send cookies (credentials), so every allowed website must be named explicitly.
            raise ValueError("CORS_ORIGINS can't contain '*'; list each frontend address")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def cookies_secure(self) -> bool:
        return self.cookie_secure or self.environment == "production"

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    """Read the settings once and reuse them everywhere."""
    return Settings()
