"""An invitation for someone to join an organization with a given role."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, Timestamps, UUIDPrimaryKey, utcnow
from app.db.timeutil import as_utc
from app.models.enums import UserRole
from app.models.user import role_column_type


class Invitation(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "invitations"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    email: Mapped[str] = mapped_column(String(320), index=True)
    role: Mapped[UserRole] = mapped_column(role_column_type())
    department_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)  # FK added in Phase 3
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    invited_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))

    @property
    def status(self) -> str:
        """pending | accepted | revoked | expired (worked out, not stored)."""
        if self.accepted_at:
            return "accepted"
        if self.revoked_at:
            return "revoked"
        if as_utc(self.expires_at) < utcnow():
            return "expired"
        return "pending"
