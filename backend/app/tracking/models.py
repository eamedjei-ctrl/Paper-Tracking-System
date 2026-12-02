"""Tables for physical document tracking.

The Movement table is the heart of the system: one row per hand-over, never edited or deleted,
so a document's movements ordered by time are its complete history.
"""
import enum
from datetime import date, datetime, timezone

from sqlalchemy import (Boolean, CheckConstraint, Date, DateTime, Enum, ForeignKey, Index, Integer, String, Text)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _enum(cls):
    return Enum(cls, values_callable=lambda e: [m.value for m in e], native_enum=False, validate_strings=True,
                length=20)


class Role(str, enum.Enum):
    ADMIN = "admin"
    STAFF = "staff"
    VIEWER = "viewer"


class Status(str, enum.Enum):
    RECEIVED = "Received"
    IN_REVIEW = "In Review"
    APPROVED = "Approved"
    REJECTED = "Rejected"
    ARCHIVED = "Archived"


class Priority(str, enum.Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class Department(Base):
    __tablename__ = "departments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    location: Mapped[str] = mapped_column(String(200), default="")

    users: Mapped[list["User"]] = relationship(back_populates="department")


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)  # stored lower-case
    password_hash: Mapped[str] = mapped_column(String(200))  # bcrypt; plain passwords are never stored
    role: Mapped[Role] = mapped_column(_enum(Role), default=Role.STAFF)
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id", ondelete="SET NULL"), index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    department: Mapped[Department | None] = relationship(back_populates="users")

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role.value})>"


class DocumentSequence(Base):
    """Last tracking number used per year. Lets DOC-2026-0001 restart at 0001 each January."""
    __tablename__ = "document_sequences"
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_value: Mapped[int] = mapped_column(Integer, default=0)


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        Index("ix_documents_status", "status"),
        Index("ix_documents_due_date", "due_date"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tracking_number: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(300))
    doc_type: Mapped[str] = mapped_column(String(60), default="")  # e.g. Memo, Letter, Invoice
    description: Mapped[str] = mapped_column(Text, default="")
    current_holder_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    current_department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id", ondelete="SET NULL"),
                                                              index=True)
    status: Mapped[Status] = mapped_column(_enum(Status), default=Status.RECEIVED)
    priority: Mapped[Priority] = mapped_column(_enum(Priority), default=Priority.NORMAL)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    due_date: Mapped[date | None] = mapped_column(Date)

    current_holder: Mapped[User | None] = relationship(foreign_keys=[current_holder_id])
    current_department: Mapped[Department | None] = relationship(foreign_keys=[current_department_id])
    created_by: Mapped[User | None] = relationship(foreign_keys=[created_by_id])
    movements: Mapped[list["Movement"]] = relationship(back_populates="document", order_by="Movement.moved_at",
                                                       cascade="all, delete-orphan")
    attachments: Mapped[list["Attachment"]] = relationship(back_populates="document", cascade="all, delete-orphan")


class Movement(Base):
    """One hand-over of a paper. from_* is empty for the first entry (document registered)."""
    __tablename__ = "movements"
    __table_args__ = (Index("ix_movements_document_time", "document_id", "moved_at"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    from_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    from_department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id", ondelete="SET NULL"))
    to_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    to_department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id", ondelete="SET NULL"))
    moved_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    moved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    remarks: Mapped[str] = mapped_column(Text, default="")

    document: Mapped[Document] = relationship(back_populates="movements")
    from_user: Mapped[User | None] = relationship(foreign_keys=[from_user_id])
    from_department: Mapped[Department | None] = relationship(foreign_keys=[from_department_id])
    to_user: Mapped[User | None] = relationship(foreign_keys=[to_user_id])
    to_department: Mapped[Department | None] = relationship(foreign_keys=[to_department_id])
    moved_by: Mapped[User | None] = relationship(foreign_keys=[moved_by_id])


class Attachment(Base):
    """A scanned copy (PDF or image). The file lives on disk; file_path is relative to the upload folder."""
    __tablename__ = "attachments"
    __table_args__ = (CheckConstraint("content_type IN ('application/pdf','image/jpeg','image/png')",
                                      name="ck_attachments_content_type"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    file_path: Mapped[str] = mapped_column(String(500), unique=True)
    original_name: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(50))
    size_bytes: Mapped[int] = mapped_column(Integer)
    uploaded_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    document: Mapped[Document] = relationship(back_populates="attachments")
    uploaded_by: Mapped[User | None] = relationship()


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_recipient_read", "recipient_id", "is_read"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    recipient_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    document_id: Mapped[int | None] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    message: Mapped[str] = mapped_column(String(500))
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    recipient: Mapped[User] = relationship()
    document: Mapped[Document | None] = relationship()


__all__ = ["Role", "Status", "Priority", "Department", "User", "DocumentSequence", "Document", "Movement",
           "Attachment", "Notification", "UniqueConstraint"]
