"""A person who logs in. Belongs to exactly one organization."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, SoftDelete, Timestamps, UUIDPrimaryKey
from app.models.enums import UserRole
from app.models.organization import Organization


def role_column_type() -> Enum:
    # Stored as plain text ("owner", "admin", ...), works the same on SQLite and PostgreSQL.
    return Enum(UserRole, native_enum=False, length=20, values_callable=lambda e: [m.value for m in e])


class User(UUIDPrimaryKey, Timestamps, SoftDelete, Base):
    __tablename__ = "users"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    full_name: Mapped[str] = mapped_column(String(200))
    # Unique across the WHOLE platform (agreed decision #1), always stored lowercase.
    email: Mapped[str] = mapped_column(String(320), unique=True)
    phone: Mapped[str | None] = mapped_column(String(30))
    hashed_password: Mapped[str] = mapped_column(String(100))
    role: Mapped[UserRole] = mapped_column(role_column_type(), default=UserRole.STAFF)
    # Departments arrive in Phase 3; the foreign key will be added then.
    department_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_superadmin: Mapped[bool] = mapped_column(Boolean, default=False)  # platform staff (us), not customers
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    organization: Mapped[Organization] = relationship(lazy="joined")
