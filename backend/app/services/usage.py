"""Monthly usage counters (SMS sent, documents created, storage). Phase 7 enforces plan limits.

The period is the calendar month in UTC, e.g. "2026-12".
Counting uses "UPDATE ... SET x = x + 1" so two requests at once can't lose a count.
"""

import uuid
from datetime import datetime

from sqlalchemy import update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.models.usage import Usage


def current_period(now: datetime | None = None) -> str:
    return (now or utcnow()).strftime("%Y-%m")


def ensure_period(db: Session, organization_id: uuid.UUID, period: str | None = None) -> str:
    """Create this month's row if it doesn't exist yet (never fails if it does)."""
    period = period or current_period()
    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    db.execute(insert(Usage).values(organization_id=organization_id, period=period).on_conflict_do_nothing())
    return period


def bump(db: Session, organization_id: uuid.UUID, *, sms_sent: int = 0, documents_created: int = 0) -> None:
    """Add to this month's counters. Doesn't commit: it joins the caller's transaction."""
    period = ensure_period(db, organization_id)
    db.execute(
        update(Usage)
        .where(Usage.organization_id == organization_id, Usage.period == period)
        .values(sms_sent=Usage.sms_sent + sms_sent, documents_created=Usage.documents_created + documents_created)
    )


def set_storage(db: Session, organization_id: uuid.UUID, storage_bytes: int) -> None:
    period = ensure_period(db, organization_id)
    db.execute(
        update(Usage)
        .where(Usage.organization_id == organization_id, Usage.period == period)
        .values(storage_used_mb=round(storage_bytes / (1024 * 1024), 2))
    )
