"""Database tables. Each class is one table; each attribute is one column.

Lists (authors, tags on notes, interests...) are stored as JSON, which works on both SQLite and PostgreSQL.
Deleting a user deletes everything they own (ondelete="CASCADE").
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


def new_id() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def Id(**kw):
    return mapped_column(String(36), primary_key=True, default=new_id, **kw)


def Owner(nullable=False):
    return mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=nullable, index=True)


def Created():
    return mapped_column(DateTime(timezone=True), default=utcnow)


# ---------- Accounts ----------

class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = Id()
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)  # stored lower-case
    password_hash: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = Created()
    last_sign_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    token_version: Mapped[int] = mapped_column(Integer, default=0)  # bump to sign out everywhere


class Profile(Base):
    __tablename__ = "profiles"
    id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), default="")
    role: Mapped[str | None] = mapped_column(String(20))
    interests: Mapped[list] = mapped_column(JSON, default=list)
    onboarded: Mapped[bool] = mapped_column(Boolean, default=False)
    weekly_goal: Mapped[int] = mapped_column(Integer, default=3)
    theme: Mapped[str] = mapped_column(String(10), default="light")
    reduce_motion: Mapped[bool] = mapped_column(Boolean, default=False)
    notify_reminders: Mapped[bool] = mapped_column(Boolean, default=True)
    notify_comments: Mapped[bool] = mapped_column(Boolean, default=True)
    blocked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    blocked_reason: Mapped[str | None] = mapped_column(String(500))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = Created()
    updated_at: Mapped[datetime] = Created()


class Subscription(Base):
    """Written only by verified Stripe webhooks."""
    __tablename__ = "subscriptions"
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    plan: Mapped[str] = mapped_column(String(20), default="standard")
    status: Mapped[str] = mapped_column(String(20), default="none")
    stripe_customer_id: Mapped[str | None] = mapped_column(String(100), unique=True)
    stripe_subscription_id: Mapped[str | None] = mapped_column(String(100), unique=True)
    current_period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = Created()


class Admin(Base):
    __tablename__ = "admins"
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    role: Mapped[str] = mapped_column(String(10), default="admin")  # admin | owner
    created_at: Mapped[datetime] = Created()


class AdminAudit(Base):
    __tablename__ = "admin_audit"
    id: Mapped[str] = Id()
    admin_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"))
    admin_email: Mapped[str] = mapped_column(String(320))
    action: Mapped[str] = mapped_column(String(20))
    target_user_id: Mapped[str | None] = mapped_column(String(36))
    target_email: Mapped[str | None] = mapped_column(String(320))
    reason: Mapped[str | None] = mapped_column(String(500))
    at: Mapped[datetime] = Created()


class PasswordReset(Base):
    __tablename__ = "password_resets"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = Owner()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


# ---------- Papers ----------

class Paper(Base):
    __tablename__ = "papers"
    id: Mapped[str] = Id()
    owner_id: Mapped[str] = Owner()
    title: Mapped[str] = mapped_column(String(500))
    authors: Mapped[list] = mapped_column(JSON, default=list)  # [{given, family}]
    year: Mapped[int | None] = mapped_column(Integer)
    venue: Mapped[str] = mapped_column(String(500), default="")
    abstract: Mapped[str] = mapped_column(Text, default="")
    doi: Mapped[str] = mapped_column(String(200), default="")
    url: Mapped[str] = mapped_column(String(2000), default="")
    status: Mapped[str] = mapped_column(String(20), default="unread")
    priority: Mapped[str] = mapped_column(String(10), default="medium")
    progress: Mapped[int] = mapped_column(Integer, default=0)
    metadata_source: Mapped[str] = mapped_column(String(20), default="manual")
    pdf_path: Mapped[str | None] = mapped_column(String(300))
    pdf_name: Mapped[str | None] = mapped_column(String(200))
    pdf_size: Mapped[int | None] = mapped_column(BigInteger)
    assigned_to: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = Created()
    updated_at: Mapped[datetime] = Created()


class PaperNote(Base):
    """Private notes. Never shown to collaborators."""
    __tablename__ = "paper_notes"
    paper_id: Mapped[str] = mapped_column(String(36), ForeignKey("papers.id", ondelete="CASCADE"), primary_key=True)
    owner_id: Mapped[str] = Owner()
    summary: Mapped[str] = mapped_column(Text, default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    takeaways: Mapped[list] = mapped_column(JSON, default=list)
    questions: Mapped[list] = mapped_column(JSON, default=list)
    updated_at: Mapped[datetime] = Created()


class Task(Base):
    __tablename__ = "tasks"
    id: Mapped[str] = Id()
    paper_id: Mapped[str] = mapped_column(String(36), ForeignKey("papers.id", ondelete="CASCADE"), index=True)
    owner_id: Mapped[str] = Owner()
    text: Mapped[str] = mapped_column(String(500))
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    position: Mapped[int] = mapped_column(Integer, default=0)


class Tag(Base):
    __tablename__ = "tags"
    __table_args__ = (UniqueConstraint("owner_id", "name"),)
    id: Mapped[str] = Id()
    owner_id: Mapped[str] = Owner()
    name: Mapped[str] = mapped_column(String(40))


class PaperTag(Base):
    __tablename__ = "paper_tags"
    paper_id: Mapped[str] = mapped_column(String(36), ForeignKey("papers.id", ondelete="CASCADE"), primary_key=True)
    tag_id: Mapped[str] = mapped_column(String(36), ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True)


# ---------- Collections & sharing ----------

class Folder(Base):
    __tablename__ = "folders"
    id: Mapped[str] = Id()
    owner_id: Mapped[str] = Owner()
    name: Mapped[str] = mapped_column(String(80))
    color: Mapped[str] = mapped_column(String(7), default="#3048d6")
    created_at: Mapped[datetime] = Created()


class Collection(Base):
    __tablename__ = "collections"
    id: Mapped[str] = Id()
    owner_id: Mapped[str] = Owner()
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(String(2000), default="")
    color: Mapped[str] = mapped_column(String(7), default="#3048d6")
    goal: Mapped[int | None] = mapped_column(Integer)
    shared: Mapped[bool] = mapped_column(Boolean, default=False)
    folder_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("folders.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = Created()
    updated_at: Mapped[datetime] = Created()


class CollectionPaper(Base):
    __tablename__ = "collection_papers"
    collection_id: Mapped[str] = mapped_column(String(36), ForeignKey("collections.id", ondelete="CASCADE"), primary_key=True)
    paper_id: Mapped[str] = mapped_column(String(36), ForeignKey("papers.id", ondelete="CASCADE"), primary_key=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    added_at: Mapped[datetime] = Created()


class CollectionMember(Base):
    __tablename__ = "collection_members"
    collection_id: Mapped[str] = mapped_column(String(36), ForeignKey("collections.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    role: Mapped[str] = mapped_column(String(10))  # owner | editor | viewer


class Invitation(Base):
    __tablename__ = "invitations"
    __table_args__ = (UniqueConstraint("collection_id", "email"),)
    id: Mapped[str] = Id()
    collection_id: Mapped[str] = mapped_column(String(36), ForeignKey("collections.id", ondelete="CASCADE"))
    email: Mapped[str] = mapped_column(String(320), index=True)
    role: Mapped[str] = mapped_column(String(10))
    invited_by: Mapped[str] = Owner()
    status: Mapped[str] = mapped_column(String(10), default="pending")
    created_at: Mapped[datetime] = Created()


class Comment(Base):
    __tablename__ = "comments"
    id: Mapped[str] = Id()
    paper_id: Mapped[str] = mapped_column(String(36), ForeignKey("papers.id", ondelete="CASCADE"))
    collection_id: Mapped[str] = mapped_column(String(36), ForeignKey("collections.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[str] = Owner()
    author_name: Mapped[str] = mapped_column(String(120), default="")
    body: Mapped[str] = mapped_column(String(5000))
    created_at: Mapped[datetime] = Created()


# ---------- Personal productivity ----------

class Reminder(Base):
    __tablename__ = "reminders"
    id: Mapped[str] = Id()
    owner_id: Mapped[str] = Owner()
    paper_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("papers.id", ondelete="CASCADE"))
    text: Mapped[str] = mapped_column(String(300))
    due: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    done: Mapped[bool] = mapped_column(Boolean, default=False)


class SavedView(Base):
    __tablename__ = "saved_views"
    id: Mapped[str] = Id()
    owner_id: Mapped[str] = Owner()
    name: Mapped[str] = mapped_column(String(80))
    query: Mapped[str] = mapped_column(String(200), default="")
    filters: Mapped[dict] = mapped_column(JSON, default=dict)


class PaperApproval(Base):
    """Who signed off on a paper. Its own table so existing databases pick it up via create_all."""
    __tablename__ = "paper_approvals"
    paper_id: Mapped[str] = mapped_column(String(36), ForeignKey("papers.id", ondelete="CASCADE"), primary_key=True)
    approved_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"))
    approved_at: Mapped[datetime] = Created()


class ActivityEvent(Base):
    __tablename__ = "activity_events"
    id: Mapped[str] = Id()
    owner_id: Mapped[str] = Owner()
    paper_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("papers.id", ondelete="SET NULL"))
    kind: Mapped[str] = mapped_column(String(20))
    message: Mapped[str] = mapped_column(String(600))
    at: Mapped[datetime] = Created()
