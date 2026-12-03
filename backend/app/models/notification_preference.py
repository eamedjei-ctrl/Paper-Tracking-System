"""A user's choice of channels for one kind of event, e.g. "overdue: in-app yes, email yes, SMS no".

Only CHANGED choices are stored; anything missing uses the defaults in
app/services/notifications.py (DEFAULT_CHANNELS).
"""

import uuid

from sqlalchemy import Boolean, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, Timestamps, UUIDPrimaryKey


class NotificationPreference(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "notification_preferences"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    event: Mapped[str] = mapped_column(String(40))  # a NotificationEvent value
    in_app: Mapped[bool] = mapped_column(Boolean)
    email: Mapped[bool] = mapped_column(Boolean)
    sms: Mapped[bool] = mapped_column(Boolean)

    __table_args__ = (UniqueConstraint("user_id", "event", name="uq_notification_preferences_user_event"),)
