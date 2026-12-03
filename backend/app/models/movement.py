"""A movement = one hand-over of a document from one person to another.

Life of a movement:
    pending  --(recipient acknowledges)-->  acknowledged   (recipient becomes the holder)
    pending  --(recipient rejects)------->  rejected       (holder unchanged)
    pending  --(sender/admin cancels)---->  cancelled      (holder unchanged)

IMPORTANT RULE: the document's holder changes ONLY when the recipient acknowledges.
Until then the sender is still responsible for the paper.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Index, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPrimaryKey, utcnow
from app.models.enums import MovementStatus, text_enum


class Movement(UUIDPrimaryKey, Base):
    __tablename__ = "movements"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"))
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id"))
    from_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))  # holder when it was sent
    to_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    from_department_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("departments.id"))
    to_department_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("departments.id"))  # recipient's dept
    remarks: Mapped[str | None] = mapped_column(Text)
    moved_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))  # who clicked "transfer" (holder or admin)
    moved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    status: Mapped[MovementStatus] = mapped_column(text_enum(MovementStatus), default=MovementStatus.PENDING)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    acknowledged_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    # When it was rejected or cancelled (acknowledged_at covers the happy path).
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Optional new due date chosen by the sender. Applied to the document only when the
    # recipient ACKNOWLEDGES (if it's rejected/cancelled, the old due date stays).
    new_due_date: Mapped[date | None] = mapped_column(Date)
    # Phase 6: when the recipient was last reminded to acknowledge (at most one per day)
    last_reminder_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        Index("ix_movements_org_document", "organization_id", "document_id", "moved_at"),
        Index("ix_movements_org_to_user_status", "organization_id", "to_user_id", "status"),
        Index("ix_movements_org_moved_by_status", "organization_id", "moved_by", "status"),
    )
