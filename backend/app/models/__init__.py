"""Every model must be imported here, so Alembic sees all tables when it builds migrations."""

from app.db.base import Base  # noqa: F401
from app.models.attachment import Attachment  # noqa: F401
from app.models.audit_log import AuditLog  # noqa: F401
from app.models.department import Department  # noqa: F401
from app.models.document import Document  # noqa: F401
from app.models.enums import UserRole  # noqa: F401
from app.models.invitation import Invitation  # noqa: F401
from app.models.movement import Movement  # noqa: F401
from app.models.notification import Notification  # noqa: F401
from app.models.notification_preference import NotificationPreference  # noqa: F401
from app.models.organization import Organization  # noqa: F401
from app.models.password_reset_token import PasswordResetToken  # noqa: F401
from app.models.refresh_token import RefreshToken  # noqa: F401
from app.models.tracking_counter import TrackingCounter  # noqa: F401
from app.models.usage import Usage  # noqa: F401
from app.models.user import User  # noqa: F401
