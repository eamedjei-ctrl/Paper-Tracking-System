"""Scheduled tasks: overdue reminders (+ escalation after 3 days, no same-day duplicates),
reminders for transfers unacknowledged > 24h, weekly summary, usage period, and the CLI."""

import subprocess
import sys
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update

from app.models.document import Document
from app.models.movement import Movement
from app.models.notification import Notification
from app.models.usage import Usage
from app.workers import scheduled
from tests.factories import add_user, create_department, create_document, me, set_department, signup, transfer

# 08:00 in Accra (= UTC), the default reminder hour
EIGHT_AM = datetime(2030, 3, 4, 8, 0, tzinfo=UTC)  # a Monday


def _notes(db, user_id: str, type_: str) -> int:
    return db.scalar(select(func.count()).where(Notification.user_id == uuid.UUID(user_id), Notification.type == type_))


def _set_due(db, doc_id: str, days_ago: int) -> None:
    db.execute(
        update(Document)
        .where(Document.id == uuid.UUID(doc_id))
        .values(due_date=(EIGHT_AM - timedelta(days=days_ago)).date())
    )
    db.commit()


def test_overdue_reminds_holder_once_per_day(client, db, emails):
    owner = signup(client)
    staff = add_user(client, owner["headers"], "staff")
    doc = create_document(client, staff["headers"], "Late letter")
    _set_due(db, doc["id"], days_ago=1)

    result = scheduled.check_overdue(db, now=EIGHT_AM)
    assert result == {"documents": 1, "notifications": 1, "escalated": 0}
    assert _notes(db, staff["id"], "overdue") == 1
    assert _notes(db, me(client, owner["headers"])["id"], "overdue") == 0  # owner not told yet (1 day)
    assert any(e.to == staff["email"] and e.subject.startswith("Overdue:") for e in emails)

    # Same day again (even later that day, forced): no duplicate
    assert scheduled.check_overdue(db, now=EIGHT_AM + timedelta(hours=3), force=True)["notifications"] == 0
    # Next day at 08:00: reminded again
    assert scheduled.check_overdue(db, now=EIGHT_AM + timedelta(days=1))["notifications"] == 1
    assert _notes(db, staff["id"], "overdue") == 2


def test_overdue_more_than_3_days_escalates_to_head_and_admins(client, db):
    owner = signup(client)
    h = owner["headers"]
    staff = add_user(client, h, "staff")
    head = add_user(client, h, "staff")
    admin = add_user(client, h, "admin")
    bystander = add_user(client, h, "staff")
    dept = create_department(client, h, "Registry", head_user_id=head["id"])
    set_department(client, h, staff["id"], dept["id"])
    doc = create_document(client, staff["headers"])
    _set_due(db, doc["id"], days_ago=4)

    result = scheduled.check_overdue(db, now=EIGHT_AM)
    assert result["escalated"] == 1 and result["notifications"] == 4  # holder + head + admin + owner
    for person in (staff["id"], head["id"], admin["id"], me(client, h)["id"]):
        assert _notes(db, person, "overdue") == 1
    assert _notes(db, bystander["id"], "overdue") == 0


def test_overdue_runs_only_at_8am_unless_forced_and_skips_closed(client, db):
    owner = signup(client)
    doc = create_document(client, owner["headers"])
    _set_due(db, doc["id"], days_ago=2)
    assert scheduled.check_overdue(db, now=EIGHT_AM - timedelta(hours=1))["documents"] == 0
    assert scheduled.check_overdue(db, now=EIGHT_AM - timedelta(hours=1), force=True)["documents"] == 1

    done = create_document(client, owner["headers"])
    _set_due(db, done["id"], days_ago=2)
    for s in ("in_review", "approved"):
        client.patch(f"/api/v1/documents/{done['id']}/status", json={"status": s}, headers=owner["headers"])
    assert scheduled.check_overdue(db, now=EIGHT_AM + timedelta(days=1))["documents"] == 1  # only the open one


def test_unacknowledged_transfers_get_daily_reminder_after_24h(client, db, emails):
    owner = signup(client)
    a = add_user(client, owner["headers"], "staff")
    b = add_user(client, owner["headers"], "staff")
    old = transfer(client, a["headers"], create_document(client, a["headers"])["id"], b["id"]).json()
    transfer(client, a["headers"], create_document(client, a["headers"])["id"], b["id"])  # recent one
    db.execute(
        update(Movement).where(Movement.id == uuid.UUID(old["id"])).values(moved_at=EIGHT_AM - timedelta(hours=30))
    )
    db.execute(
        update(Movement).where(Movement.id != uuid.UUID(old["id"])).values(moved_at=EIGHT_AM - timedelta(hours=2))
    )
    db.commit()

    assert scheduled.remind_unacknowledged(db, now=EIGHT_AM) == {"reminders": 1}
    assert _notes(db, b["id"], "unacknowledged_reminder") == 1
    assert any(e.to == b["email"] and "confirm receipt" in e.subject for e in emails)
    assert scheduled.remind_unacknowledged(db, now=EIGHT_AM + timedelta(hours=1), force=True) == {"reminders": 0}


def test_weekly_summary_goes_to_admins_and_owners_once(client, db):
    owner = signup(client)
    admin = add_user(client, owner["headers"], "admin")
    staff = add_user(client, owner["headers"], "staff")
    create_document(client, owner["headers"])
    assert scheduled.weekly_summary(db, now=EIGHT_AM + timedelta(days=1))["organizations"] == 0  # Tuesday
    result = scheduled.weekly_summary(db, now=EIGHT_AM)  # Monday 08:00
    assert result == {"organizations": 1, "notifications": 2}
    assert _notes(db, admin["id"], "weekly_summary") == 1 and _notes(db, staff["id"], "weekly_summary") == 0
    assert scheduled.weekly_summary(db, now=EIGHT_AM, force=True)["organizations"] == 0  # not twice a day


def test_usage_period_rows(client, db):
    signup(client)
    signup(client)
    r = scheduled.start_usage_period(db, now=datetime(2031, 1, 1, 0, 5, tzinfo=UTC))
    assert r == {"period": "2031-01", "organizations": 2}
    assert db.scalar(select(func.count()).select_from(Usage).where(Usage.period == "2031-01")) == 2
    scheduled.start_usage_period(db, now=datetime(2031, 1, 1, 0, 5, tzinfo=UTC))  # safe to run twice
    assert db.scalar(select(func.count()).select_from(Usage).where(Usage.period == "2031-01")) == 2


def test_cli_runs_a_task():
    import os

    env = {**os.environ}  # conftest already points DATABASE_URL at the test database
    r = subprocess.run(
        [sys.executable, "-m", "app.workers.cli", "usage", "--inline"], capture_output=True, text=True, env=env
    )
    assert r.returncode == 0, r.stderr
    assert '"task": "usage"' in r.stdout
