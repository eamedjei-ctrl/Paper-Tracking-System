"""An organization = one customer (a company, school, ministry...). Every other record belongs to one."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, Timestamps, UUIDPrimaryKey


class Organization(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(80), unique=True)  # URL-friendly name, e.g. "kido-ltd"
    # Start of every tracking number, e.g. "KIDO" -> KIDO-2026-000123. 2-10 uppercase letters/digits.
    tracking_prefix: Mapped[str] = mapped_column(String(10), unique=True)
    logo_url: Mapped[str | None] = mapped_column(String(500))
    phone: Mapped[str | None] = mapped_column(String(30))
    email: Mapped[str | None] = mapped_column(String(320))
    timezone: Mapped[str] = mapped_column(String(64), default="Africa/Accra")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # End of the free trial (14 days after signup). TODO(Phase 7): moves to the Subscription table.
    trial_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
