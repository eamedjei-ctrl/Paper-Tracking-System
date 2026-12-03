"""A document being tracked (a letter, a file, a memo...)."""

import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, String, Text, and_, func, literal_column
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, SoftDelete, Timestamps, UUIDPrimaryKey, utcnow
from app.models.enums import CLOSED_STATUSES, DocumentPriority, DocumentStatus, text_enum


def today() -> date:
    """Today's date (UTC). One function, so tests can pretend it's another day."""
    return utcnow().date()


def search_vector_sql():
    """PostgreSQL full-text "search vector" of a document: its title, description and tracking
    number broken into words. 'simple' = no English stemming, which suits names and numbers.
    The GIN index below is built on EXACTLY this expression, so searches can use it."""
    text = (
        func.coalesce(literal_column("title"), "")
        + " "
        + func.coalesce(literal_column("description"), "")
        + " "
        + literal_column("tracking_number")
    )
    return func.to_tsvector(literal_column("'simple'"), text)


class Document(UUIDPrimaryKey, Timestamps, SoftDelete, Base):
    __tablename__ = "documents"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"))  # indexed below
    # e.g. KNUST-2026-0042. Unique across the whole platform (prefixes are unique too).
    tracking_number: Mapped[str] = mapped_column(String(40), unique=True)
    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text)
    document_type: Mapped[str | None] = mapped_column(String(80))  # free text, e.g. "letter", "memo"
    priority: Mapped[DocumentPriority] = mapped_column(text_enum(DocumentPriority), default=DocumentPriority.NORMAL)
    status: Mapped[DocumentStatus] = mapped_column(text_enum(DocumentStatus), default=DocumentStatus.RECEIVED)
    is_confidential: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    current_holder_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    current_department_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("departments.id"))
    due_date: Mapped[date | None] = mapped_column(Date)
    last_moved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # last acknowledged hand-over
    # Phase 6: when the last overdue reminder was sent (at most one per day)
    last_reminder_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The transfer waiting for acknowledgement, if any (at most one at a time).
    # use_alter: documents and movements point at each other; this FK is added after both tables exist.
    pending_movement_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("movements.id", use_alter=True, name="fk_documents_pending_movement_id_movements")
    )

    # Indexes for the most common list filters. Each starts with organization_id because
    # every query is filtered by organization first (tenant isolation).
    __table_args__ = (
        Index("ix_documents_org_status", "organization_id", "status"),
        Index("ix_documents_org_department", "organization_id", "current_department_id"),
        Index("ix_documents_org_holder", "organization_id", "current_holder_id"),
        Index("ix_documents_org_created", "organization_id", "created_at"),
        Index("ix_documents_org_due", "organization_id", "due_date"),
        # Full-text search index (PostgreSQL only; SQLite has no tsvector). See search_vector().
        Index("ix_documents_search_fts", search_vector_sql(), postgresql_using="gin").ddl_if(dialect="postgresql"),
    )

    @hybrid_property
    def is_overdue(self) -> bool:
        """Overdue = the due date has passed AND the document isn't closed yet."""
        return self.due_date is not None and self.due_date < today() and self.status not in CLOSED_STATUSES

    @is_overdue.inplace.expression
    @classmethod
    def _is_overdue_sql(cls):
        # The same rule as SQL, so `?overdue=true` filters inside the database.
        return and_(cls.due_date.is_not(None), cls.due_date < today(), cls.status.not_in(CLOSED_STATUSES))
