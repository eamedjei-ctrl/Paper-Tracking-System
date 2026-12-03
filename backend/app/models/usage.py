"""How much each organization used in a month: SMS sent, documents created, storage.
Phase 7 compares these with the plan's limits. One row per (organization, "YYYY-MM")."""

import uuid

from sqlalchemy import ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Usage(Base):
    __tablename__ = "usage"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), primary_key=True)
    period: Mapped[str] = mapped_column(String(7), primary_key=True)  # e.g. "2026-12" (UTC month)
    sms_sent: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    documents_created: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    storage_used_mb: Mapped[float] = mapped_column(Numeric(12, 2), default=0, server_default="0")
