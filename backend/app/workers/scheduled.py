"""Scheduled tasks: things that happen on a timetable instead of when someone clicks.

The worker runs run_hourly() at the start of every hour. Each organization has its own timezone,
so every task checks "is it 08:00 THERE right now?" before acting for that organization.

- check_overdue          daily 08:00: holder of each overdue document gets a reminder. More than
                         3 days overdue: also the head of its current department and all admins/owners.
                         At most one reminder per document per day (documents.last_reminder_sent_at).
- remind_unacknowledged  daily 08:00: recipients of transfers waiting more than 24 hours.
                         At most one per transfer per day (movements.last_reminder_sent_at).
- weekly_summary         Mondays 08:00: the week in numbers, to admins and owners.
- start_usage_period     daily just after midnight (UTC): makes sure this month's usage row exists
                         (so on the 1st of the month a new period starts).

Times/hours come from .env (REMINDER_HOUR, WEEKLY_SUMMARY_WEEKDAY, WEEKLY_SUMMARY_HOUR, ...).
Every task can also be run by hand:  python -m app.workers.cli overdue   (see cli.py)
`force=True` (used by the CLI) skips the "is it 08:00?" check, but never the once-a-day rule.
"""

import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.base import utcnow
from app.db.timeutil import as_utc
from app.models.audit_log import AuditLog
from app.models.department import Department
from app.models.document import Document
from app.models.enums import CLOSED_STATUSES, MovementStatus, NotificationEvent, UserRole
from app.models.movement import Movement
from app.models.organization import Organization
from app.models.user import User
from app.services import usage
from app.services.notifications import notify, short_name

log = logging.getLogger("app.scheduled")


def _tz(org: Organization):
    try:
        return ZoneInfo(org.timezone or "UTC")
    except ZoneInfoNotFoundError:
        return ZoneInfo("UTC")


def _same_local_day(when: datetime | None, now: datetime, tz) -> bool:
    return when is not None and as_utc(when).astimezone(tz).date() == now.astimezone(tz).date()


def _active_orgs(db: Session) -> list[Organization]:
    return list(db.scalars(select(Organization).where(Organization.is_active.is_(True))))


def _admins(db: Session, org: Organization) -> list[User]:
    return list(
        db.scalars(
            select(User).where(
                User.organization_id == org.id,
                User.role.in_([UserRole.ADMIN, UserRole.OWNER]),
                User.is_active.is_(True),
                User.deleted_at.is_(None),
            )
        )
    )


def _doc_data(doc: Document) -> dict:
    return {"tracking_number": doc.tracking_number, "title": doc.title, "link": f"/documents/{doc.id}"}


# ---------------------------------------------------------------- overdue


def check_overdue(db: Session, now: datetime | None = None, force: bool = False) -> dict:
    s = get_settings()
    now = now or utcnow()
    result = {"documents": 0, "notifications": 0, "escalated": 0}
    for org in _active_orgs(db):
        tz = _tz(org)
        local = now.astimezone(tz)
        if not force and local.hour != s.reminder_hour:
            continue
        today = local.date()
        docs = db.scalars(
            select(Document).where(
                Document.organization_id == org.id,
                Document.deleted_at.is_(None),
                Document.due_date < today,
                Document.status.not_in(CLOSED_STATUSES),
            )
        ).all()
        for doc in docs:
            if _same_local_day(doc.last_reminder_sent_at, now, tz):
                continue  # already reminded today
            days = (today - doc.due_date).days
            escalated = days > s.overdue_escalation_days
            holder = db.get(User, doc.current_holder_id) if doc.current_holder_id else None
            recipients: dict = {}
            if holder:
                recipients[holder.id] = holder
            if escalated:
                dept = db.get(Department, doc.current_department_id) if doc.current_department_id else None
                if dept and dept.head_user_id and dept.deleted_at is None:
                    head = db.get(User, dept.head_user_id)
                    if head:
                        recipients[head.id] = head
                for admin in _admins(db, org):
                    recipients[admin.id] = admin
            # Mark first and commit: even if sending crashes half-way, nobody gets it twice today.
            doc.last_reminder_sent_at = now
            db.commit()
            data = {
                **_doc_data(doc),
                "days_overdue": days,
                "due_date": doc.due_date.isoformat(),
                "holder_name": holder.full_name if holder else "nobody",
                "escalation_days": s.overdue_escalation_days,
            }
            for user in recipients.values():
                notify(db, user, NotificationEvent.OVERDUE, {**data, "escalated": user is not holder and escalated})
                result["notifications"] += 1
            result["documents"] += 1
            result["escalated"] += int(escalated)
    log.info("overdue check", extra={"extra_fields": result})
    return result


# ---------------------------------------------------------------- unacknowledged transfers


def remind_unacknowledged(db: Session, now: datetime | None = None, force: bool = False) -> dict:
    s = get_settings()
    now = now or utcnow()
    result = {"reminders": 0}
    cutoff = now - timedelta(hours=s.unacknowledged_after_hours)
    for org in _active_orgs(db):
        tz = _tz(org)
        if not force and now.astimezone(tz).hour != s.reminder_hour:
            continue
        movements = db.scalars(
            select(Movement).where(
                Movement.organization_id == org.id,
                Movement.status == MovementStatus.PENDING,
                Movement.moved_at < cutoff,
            )
        ).all()
        for mv in movements:
            if _same_local_day(mv.last_reminder_sent_at, now, tz):
                continue
            doc = db.get(Document, mv.document_id)
            if doc is None or doc.deleted_at is not None:
                continue
            mv.last_reminder_sent_at = now
            db.commit()
            sender = db.get(User, mv.moved_by)
            hours = int((now - as_utc(mv.moved_at)).total_seconds() // 3600)
            data = {
                **_doc_data(doc),
                "sender": sender.full_name if sender else "",
                "sender_short": short_name(sender.full_name if sender else ""),
                "hours": hours,
            }
            notify(db, db.get(User, mv.to_user_id), NotificationEvent.UNACKNOWLEDGED_REMINDER, data)
            result["reminders"] += 1
    log.info("unacknowledged reminders", extra={"extra_fields": result})
    return result


# ---------------------------------------------------------------- weekly summary


def weekly_numbers(db: Session, org: Organization, now: datetime) -> dict:
    since = now - timedelta(days=7)
    created = db.scalar(
        select(func.count()).where(
            Document.organization_id == org.id, Document.deleted_at.is_(None), Document.created_at >= since
        )
    )
    completed = db.scalar(
        select(func.count()).where(
            AuditLog.organization_id == org.id,
            AuditLog.action == "document.status_changed",
            AuditLog.details["to"].as_string().in_(["approved", "rejected"]),
            AuditLog.created_at >= since,
        )
    )
    overdue = db.scalar(
        select(func.count()).where(
            Document.organization_id == org.id, Document.deleted_at.is_(None), Document.is_overdue
        )
    )
    pending = db.scalar(
        select(func.count()).where(
            Document.organization_id == org.id,
            Document.deleted_at.is_(None),
            Document.pending_movement_id.is_not(None),
        )
    )
    return {"created": created or 0, "completed": completed or 0, "overdue": overdue or 0, "pending_acks": pending or 0}


def weekly_summary(db: Session, now: datetime | None = None, force: bool = False) -> dict:
    s = get_settings()
    now = now or utcnow()
    result = {"organizations": 0, "notifications": 0}
    for org in _active_orgs(db):
        tz = _tz(org)
        local = now.astimezone(tz)
        if not force and (local.weekday() != s.weekly_summary_weekday or local.hour != s.weekly_summary_hour):
            continue
        if _same_local_day(org.last_weekly_summary_at, now, tz):
            continue
        org.last_weekly_summary_at = now
        db.commit()
        data = {**weekly_numbers(db, org, now), "link": "/dashboard"}
        for admin in _admins(db, org):
            notify(db, admin, NotificationEvent.WEEKLY_SUMMARY, data)
            result["notifications"] += 1
        result["organizations"] += 1
    log.info("weekly summary", extra={"extra_fields": result})
    return result


# ---------------------------------------------------------------- usage period


def start_usage_period(db: Session, now: datetime | None = None, force: bool = False) -> dict:
    period = usage.current_period(now)
    orgs = _active_orgs(db)
    for org in orgs:
        usage.ensure_period(db, org.id, period)
    db.commit()
    return {"period": period, "organizations": len(orgs)}


def run_hourly(db: Session, now: datetime | None = None) -> dict:
    """What the worker runs at the start of every hour."""
    return {
        "overdue": check_overdue(db, now),
        "unacknowledged": remind_unacknowledged(db, now),
        "weekly_summary": weekly_summary(db, now),
    }


TASKS = {
    "overdue": check_overdue,
    "unacknowledged": remind_unacknowledged,
    "weekly-summary": weekly_summary,
    "usage": start_usage_period,
}
