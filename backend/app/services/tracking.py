"""Tracking numbers: {ORG_PREFIX}-{YEAR}-{sequence}, e.g. KNUST-2026-0042.

- Each organization counts on its own (KNUST-2026-0001 and KIDO-2026-0001 can both exist).
- The count restarts at 0001 every year. "Year" means the year in the organization's own
  timezone (Organization.timezone, default Africa/Accra, which is the same as UTC).
- The sequence has at least 4 digits and simply grows after 9999 (KNUST-2026-10000).

HOW WE PREVENT DUPLICATE NUMBERS (even when 20 people click "Create" at the same moment)
-----------------------------------------------------------------------------------------
The last number used is stored in a row of `tracking_counters` (organization, year, last_value).

1. Make sure the row exists: INSERT ... ON CONFLICT DO NOTHING. If two requests both try to
   create the first row of the year, the database lets exactly one insert win and quietly
   ignores the other, so there is no crash and no second row.
2. Lock the row: SELECT ... FOR UPDATE. The first request to get here holds the lock;
   every other request for the SAME organization WAITS at this line until the first one
   finishes its transaction (commit or rollback).
3. Add 1 to last_value. Because only the lock holder can read+write the row, nobody else
   can read the same old value. After it commits, the next waiter reads the new value.

This must run inside the same transaction that inserts the document, so the lock is held
until the document is saved. If anything fails, the rollback undoes the +1 as well, so no
number is "used up" by a failed request.

Safety net: documents.tracking_number has a UNIQUE constraint, so even a bug here could never
store the same number twice (the database would refuse the second one).

(SQLite, used by the tests, ignores FOR UPDATE, but SQLite only allows one writer at a time,
which gives the same protection. tests/test_tracking_concurrency.py checks PostgreSQL for real.)
"""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.models.organization import Organization
from app.models.tracking_counter import TrackingCounter


def now_utc() -> datetime:
    """The current time. A separate function so tests can pretend it's another year."""
    return datetime.now(UTC)


def current_year(organization: Organization) -> int:
    """The year right now in the organization's timezone (UTC if the timezone is unknown)."""
    try:
        tz = ZoneInfo(organization.timezone or "UTC")
    except ZoneInfoNotFoundError:
        tz = UTC
    return now_utc().astimezone(tz).year


def format_tracking_number(prefix: str, year: int, sequence: int) -> str:
    return f"{prefix}-{year}-{sequence:04d}"  # :04d = pad to 4 digits; bigger numbers just grow


def next_tracking_number(db: Session, organization: Organization) -> str:
    """Reserve the next number for this organization. Call inside the transaction that
    creates the document, and commit only after the document is added."""
    year = current_year(organization)
    key = {"organization_id": organization.id, "year": year}

    # Step 1: create this year's counter row if it doesn't exist yet (never fails on a race).
    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    db.execute(insert(TrackingCounter).values(**key, last_value=0).on_conflict_do_nothing())

    # Step 2: lock the row. Other requests for this organization wait here until we commit.
    counter = db.scalars(
        select(TrackingCounter)
        .where(TrackingCounter.organization_id == organization.id, TrackingCounter.year == year)
        .with_for_update()
        .execution_options(populate_existing=True)  # always use the freshly read value
    ).one()

    # Step 3: take the next number.
    counter.last_value += 1
    db.flush()
    return format_tracking_number(organization.tracking_prefix, year, counter.last_value)
