"""Fixed lists of values used by several tables."""

import enum


class UserRole(enum.StrEnum):
    """What a user may do inside their organization. Highest first."""

    OWNER = "owner"  # everything, including billing and making other owners
    ADMIN = "admin"  # manage users, departments, settings
    STAFF = "staff"  # day-to-day work with documents
    VIEWER = "viewer"  # read only


# Higher number = more power. Used by require_role() in app/core/permissions.py.
ROLE_RANK = {UserRole.VIEWER: 0, UserRole.STAFF: 1, UserRole.ADMIN: 2, UserRole.OWNER: 3}


class DocumentStatus(enum.StrEnum):
    """Where a document is in its life. Allowed moves are listed in app/services/status.py."""

    RECEIVED = "received"  # just logged in
    IN_REVIEW = "in_review"  # someone is working on it
    APPROVED = "approved"
    REJECTED = "rejected"  # can go back to review, or be archived
    ARCHIVED = "archived"  # finished; can no longer be edited


# A document in one of these states is "closed": it can never be overdue.
CLOSED_STATUSES = (DocumentStatus.APPROVED, DocumentStatus.REJECTED, DocumentStatus.ARCHIVED)


class DocumentPriority(enum.StrEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


# Higher number = more urgent. Used to sort by priority (urgent > high > normal > low).
PRIORITY_RANK = {
    DocumentPriority.LOW: 0,
    DocumentPriority.NORMAL: 1,
    DocumentPriority.HIGH: 2,
    DocumentPriority.URGENT: 3,
}


def text_enum(enum_cls: type[enum.Enum], length: int = 20):
    """Store an enum as plain text ("in_review", ...). Works the same on SQLite and PostgreSQL,
    and adding a new value later needs no database migration of an enum type."""
    from sqlalchemy import Enum

    return Enum(enum_cls, native_enum=False, length=length, values_callable=lambda e: [m.value for m in e])


class MovementStatus(enum.StrEnum):
    """A transfer from one person to another."""

    PENDING = "pending"  # sent, waiting for the recipient to confirm they have it
    ACKNOWLEDGED = "acknowledged"  # recipient confirmed: they are now the holder
    REJECTED = "rejected"  # recipient refused it: the sender still holds it
    CANCELLED = "cancelled"  # sender (or an admin) called it back before it was confirmed


class NotificationEvent(enum.StrEnum):
    """Things a user can be told about. Each has its own on/off switches per channel."""

    DOCUMENT_SENT = "document_sent"  # someone sent you a document
    TRANSFER_ACKNOWLEDGED = "transfer_acknowledged"  # the recipient confirmed receipt
    TRANSFER_REJECTED = "transfer_rejected"
    TRANSFER_CANCELLED = "transfer_cancelled"
    OVERDUE = "overdue"  # a document you hold (or oversee) is overdue
    UNACKNOWLEDGED_REMINDER = "unacknowledged_reminder"  # please confirm a document sent to you
    WEEKLY_SUMMARY = "weekly_summary"  # admins/owners: the week in numbers
