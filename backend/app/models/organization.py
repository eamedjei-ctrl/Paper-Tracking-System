"""An organization = one customer (a company, school, ministry...). Every other record belongs to one."""

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, String, false, true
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
    # Phase 5: may the public look documents up by tracking number (GET /public/track/...)?
    public_tracking_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    # Phase 5: total size of all (non-deleted) attachments. Phase 7 enforces plan limits with it.
    storage_bytes_used: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    # Phase 6: may this organization send SMS at all (they cost money)? Off until an admin turns it on.
    sms_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # Phase 6: when the last weekly summary went out (so it's sent once per week only)
    last_weekly_summary_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
