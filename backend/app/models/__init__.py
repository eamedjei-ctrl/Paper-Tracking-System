"""Every model must be imported here, so Alembic sees all tables when it builds migrations."""

from app.db.base import Base  # noqa: F401
from app.models.enums import UserRole  # noqa: F401
from app.models.invitation import Invitation  # noqa: F401
from app.models.organization import Organization  # noqa: F401
from app.models.password_reset_token import PasswordResetToken  # noqa: F401
from app.models.refresh_token import RefreshToken  # noqa: F401
from app.models.user import User  # noqa: F401
