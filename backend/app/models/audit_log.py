"""A permanent record of who did what, and when ("Ama changed KIDO-2026-0001 to approved").

Rows are only ever added, never changed or deleted. Written by app/services/audit.py.
"""

import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPrimaryKey, utcnow


class AuditLog(UUIDPrimaryKey, Base):
    __tablename__ = "audit_logs"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"))
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))  # None = done by the system
    action: Mapped[str] = mapped_column(String(60))  # e.g. "document.status_changed"
    entity_type: Mapped[str] = mapped_column(String(40))  # e.g. "document", "department"
    entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    details: Mapped[dict] = mapped_column(JSON, default=dict)  # anything useful, e.g. {"from": .., "to": ..}
    ip_address: Mapped[str | None] = mapped_column(String(45))  # filled in from Phase 4
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        Index("ix_audit_logs_org_created", "organization_id", "created_at"),
        Index("ix_audit_logs_entity", "entity_type", "entity_id"),
    )
