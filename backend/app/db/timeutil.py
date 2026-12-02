"""SQLite forgets the timezone on stored dates; PostgreSQL keeps it. This makes them comparable."""

from datetime import UTC, datetime


def as_utc(dt: datetime) -> datetime:
    """Treat a date without timezone as UTC (we only ever store UTC)."""
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt
