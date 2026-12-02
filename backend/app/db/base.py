"""The building blocks every table shares.

- Base:           every model class inherits from this, so SQLAlchemy and Alembic can find it.
- UUIDPrimaryKey: `id` column holding a random UUID (hard to guess, unlike 1, 2, 3...).
- Timestamps:     `created_at` and `updated_at`, filled in automatically.
- SoftDelete:     `deleted_at`. Deleting sets this date instead of erasing the row,
                  so mistakes can be undone and history stays intact.
- TenantScoped:   `organization_id`. Every table that belongs to one customer
                  organization gets this column (used from Phase 2 on).
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, MetaData, Uuid
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Predictable names for indexes and constraints. Alembic needs these to change them later.
NAMING = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def utcnow() -> datetime:
    """Store every time in UTC; convert to the organization's timezone only for display."""
    return datetime.now(UTC)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


class UUIDPrimaryKey:
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)


class Timestamps:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class SoftDelete:
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None
