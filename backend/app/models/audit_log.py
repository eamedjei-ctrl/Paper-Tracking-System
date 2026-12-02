"""A permanent record of who did what, and when ("Ama changed KIDO-2026-0001 to approved").

Rows are only ever ADDED, never changed or deleted:
- the API has no endpoint to edit or delete them (only GET), and
- the guard at the bottom of this file makes SQLAlchemy refuse any UPDATE or DELETE of an
  AuditLog object, so a programming mistake can't change history either.
Written by app/services/audit.py.
"""

import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String, Uuid, event
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UUIDPrimaryKey, utcnow
from app.models.user import User


class AuditLog(UUIDPrimaryKey, Base):
    __tablename__ = "audit_logs"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"))
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))  # None = done by the system
    action: Mapped[str] = mapped_column(String(60))  # e.g. "document.status_changed"
    entity_type: Mapped[str] = mapped_column(String(40))  # e.g. "document", "department"
    entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    details: Mapped[dict] = mapped_column(JSON, default=dict)  # anything useful, e.g. {"from": .., "to": ..}
    ip_address: Mapped[str | None] = mapped_column(String(45))  # IPv4 or IPv6 of the caller
    user_agent: Mapped[str | None] = mapped_column(String(300))  # which browser/app made the request
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        Index("ix_audit_logs_org_created", "organization_id", "created_at"),
        Index("ix_audit_logs_entity", "entity_type", "entity_id"),
        Index("ix_audit_logs_org_action", "organization_id", "action"),
        Index("ix_audit_logs_org_user", "organization_id", "user_id"),
    )

    # Who did it (loaded in the same query, for showing their name).
    user: Mapped[User | None] = relationship(lazy="joined")

    @property
    def user_name(self) -> str | None:
        return self.user.full_name if self.user else None


class AuditLogIsReadOnly(Exception):
    pass


@event.listens_for(AuditLog, "before_update")
@event.listens_for(AuditLog, "before_delete")
def _refuse_changes(_mapper, _connection, target: AuditLog) -> None:
    raise AuditLogIsReadOnly("Audit log entries can never be changed or deleted")
