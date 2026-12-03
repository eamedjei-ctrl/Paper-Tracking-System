"""Manager dashboard numbers. Everything is counted INSIDE the database (GROUP BY / COUNT / AVG),
never by loading documents into Python one by one.

Who sees what:
- admins and owners: the whole organization
- staff and viewers: only documents currently in THEIR department (no department = nothing),
  and confidential rules still apply (DocumentRepository.visible_query)

Definitions:
- "active"            = not approved, rejected or archived
- "processing time"   = from created to the FIRST time it became approved or rejected
- "time to acknowledge" = from a transfer being sent to the recipient confirming it
- "held for"          = since the document last changed hands (or since it was created)
Heavy results are cached in Redis for 60 seconds (app/core/cache.py).
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import Select, false, func, select
from sqlalchemy.orm import Session

from app.core.cache import cached
from app.core.permissions import has_role
from app.core.tenancy import Tenant
from app.db.base import utcnow
from app.db.timeutil import as_utc
from app.models.audit_log import AuditLog
from app.models.department import Department
from app.models.document import Document
from app.models.enums import CLOSED_STATUSES, DocumentStatus, MovementStatus, UserRole
from app.models.movement import Movement
from app.models.organization import Organization
from app.models.user import User
from app.repositories.document import DocumentRepository
from app.services.movement import humanize

COMPLETED = ("approved", "rejected")


class DashboardService:
    def __init__(self, db: Session, tenant: Tenant, user: User):
        self.db = db
        self.tenant = tenant
        self.user = user
        self.is_admin = has_role(user, UserRole.ADMIN)
        self.pg = db.get_bind().dialect.name == "postgresql"

    # ---------- helpers ----------
    def _scope(self) -> Select:
        """IDs of the documents this user's dashboard counts."""
        stmt = DocumentRepository(self.db, self.tenant).visible_query(self.user)
        if not self.is_admin:
            dept = self.user.department_id
            stmt = stmt.where(Document.current_department_id == dept if dept else false())
        return stmt.with_only_columns(Document.id)

    def _in_scope(self):
        return Document.id.in_(self._scope())

    def _seconds(self, start, end):
        """end - start in seconds, as SQL (PostgreSQL and SQLite say it differently)."""
        if self.pg:
            return func.extract("epoch", end - start)
        return (func.julianday(end) - func.julianday(start)) * 86400.0

    def _day(self, column):
        """The UTC calendar day of a timestamp, as SQL."""
        return func.date(func.timezone("UTC", column)) if self.pg else func.date(column)

    def _cache_key(self, name: str, *params) -> str:
        who = "all" if self.is_admin else f"user:{self.user.id}"
        return ":".join(["dash", str(self.tenant.organization_id), who, name, *map(str, params)])

    def _org_tz(self):
        org = self.db.get(Organization, self.tenant.organization_id)
        try:
            return ZoneInfo(org.timezone or "UTC")
        except ZoneInfoNotFoundError:
            return ZoneInfo("UTC")

    def _count(self, *conditions) -> int:
        return self.db.scalar(select(func.count()).select_from(Document).where(self._in_scope(), *conditions)) or 0

    def _completion_times(self):
        """Subquery: document id -> when it was first approved/rejected."""
        return (
            select(AuditLog.entity_id.label("doc_id"), func.min(AuditLog.created_at).label("done_at"))
            .where(
                AuditLog.organization_id == self.tenant.organization_id,
                AuditLog.action == "document.status_changed",
                AuditLog.details["to"].as_string().in_(COMPLETED),
            )
            .group_by(AuditLog.entity_id)
            .subquery()
        )

    # ---------- /summary ----------
    def summary(self) -> dict:
        return cached(self._cache_key("summary"), self._summary)

    def _summary(self) -> dict:
        rows = self.db.execute(
            select(Document.status, func.count()).where(self._in_scope()).group_by(Document.status)
        ).all()
        by_status = {s.value: 0 for s in DocumentStatus}
        by_status.update({str(DocumentStatus(s).value): n for s, n in rows})
        local_now = utcnow().astimezone(self._org_tz())
        week_start = (local_now - timedelta(days=local_now.weekday())).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        month_start = local_now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        return {
            "total": sum(by_status.values()),
            "by_status": by_status,
            "overdue": self._count(Document.is_overdue),
            "pending_acknowledgements": self._count(Document.pending_movement_id.is_not(None)),
            "created_this_week": self._count(Document.created_at >= week_start),
            "created_this_month": self._count(Document.created_at >= month_start),
        }

    # ---------- /by-department ----------
    def by_department(self) -> list[dict]:
        return cached(self._cache_key("by_department"), self._by_department)

    def _by_department(self) -> list[dict]:
        depts_q = select(Department.id, Department.name).where(
            Department.organization_id == self.tenant.organization_id, Department.deleted_at.is_(None)
        )
        if not self.is_admin:
            depts_q = depts_q.where(Department.id == self.user.department_id)
        depts = self.db.execute(depts_q.order_by(Department.name)).all()

        dept_col = Document.current_department_id
        held = dict(
            self.db.execute(
                select(dept_col, func.count())
                .where(self._in_scope(), Document.status != DocumentStatus.ARCHIVED)
                .group_by(dept_col)
            ).all()
        )
        overdue = dict(
            self.db.execute(
                select(dept_col, func.count()).where(self._in_scope(), Document.is_overdue).group_by(dept_col)
            ).all()
        )
        done = self._completion_times()
        processing = dict(
            self.db.execute(
                select(dept_col, func.avg(self._seconds(Document.created_at, done.c.done_at)))
                .join(done, done.c.doc_id == Document.id)
                .where(self._in_scope())
                .group_by(dept_col)
            ).all()
        )
        ack = dict(
            self.db.execute(
                select(Movement.to_department_id, func.avg(self._seconds(Movement.moved_at, Movement.acknowledged_at)))
                .where(
                    Movement.organization_id == self.tenant.organization_id,
                    Movement.status == MovementStatus.ACKNOWLEDGED,
                    Movement.document_id.in_(self._scope()),
                )
                .group_by(Movement.to_department_id)
            ).all()
        )
        out = []
        for dept_id, name in depts:
            proc = _round(processing.get(dept_id))
            ack_s = _round(ack.get(dept_id))
            out.append(
                {
                    "department_id": str(dept_id),
                    "department_name": name,
                    "held": held.get(dept_id, 0),
                    "overdue": overdue.get(dept_id, 0),
                    "avg_processing_seconds": proc,
                    "avg_processing": humanize(proc),
                    "avg_time_to_acknowledge_seconds": ack_s,
                    "avg_time_to_acknowledge": humanize(ack_s),
                }
            )
        return out

    # ---------- /trends ----------
    def trends(self, days: int) -> dict:
        return cached(self._cache_key("trends", days), lambda: self._trends(days))

    def _trends(self, days: int) -> dict:
        today = utcnow().date()
        start = today - timedelta(days=days - 1)
        start_dt = datetime(start.year, start.month, start.day, tzinfo=utcnow().tzinfo)
        created_day = self._day(Document.created_at)
        created = self.db.execute(
            select(created_day, func.count())
            .where(self._in_scope(), Document.created_at >= start_dt)
            .group_by(created_day)
        ).all()
        done_day = self._day(AuditLog.created_at)
        completed = self.db.execute(
            select(done_day, func.count())
            .where(
                AuditLog.organization_id == self.tenant.organization_id,
                AuditLog.action == "document.status_changed",
                AuditLog.details["to"].as_string().in_(COMPLETED),
                AuditLog.entity_id.in_(self._scope()),
                AuditLog.created_at >= start_dt,
            )
            .group_by(done_day)
        ).all()
        created_map = {str(d): n for d, n in created}
        completed_map = {str(d): n for d, n in completed}
        series = []
        for i in range(days):
            day = (start + timedelta(days=i)).isoformat()
            series.append({"date": day, "created": created_map.get(day, 0), "completed": completed_map.get(day, 0)})
        return {
            "period_days": days,
            "from": start.isoformat(),
            "to": today.isoformat(),
            "total_created": sum(p["created"] for p in series),
            "total_completed": sum(p["completed"] for p in series),
            "days": series,
        }

    # ---------- /bottlenecks ----------
    def bottlenecks(self) -> dict:
        return cached(self._cache_key("bottlenecks"), self._bottlenecks)

    def _bottlenecks(self) -> dict:
        now = utcnow()
        held_since = func.coalesce(Document.last_moved_at, Document.created_at)
        rows = self.db.execute(
            select(Document, User.full_name, Department.name, held_since.label("since"))
            .outerjoin(User, User.id == Document.current_holder_id)
            .outerjoin(Department, Department.id == Document.current_department_id)
            .where(self._in_scope(), Document.status.not_in(CLOSED_STATUSES))
            .order_by(held_since.asc(), Document.id)
            .limit(10)
        ).all()
        longest = []
        for doc, holder_name, dept_name, since in rows:
            since_dt = as_utc(since if isinstance(since, datetime) else datetime.fromisoformat(str(since)))
            seconds = int((now - since_dt).total_seconds())
            longest.append(
                {
                    "document_id": str(doc.id),
                    "tracking_number": doc.tracking_number,
                    "title": doc.title,
                    "status": DocumentStatus(doc.status).value,
                    "holder_id": str(doc.current_holder_id) if doc.current_holder_id else None,
                    "holder_name": holder_name,
                    "department_id": str(doc.current_department_id) if doc.current_department_id else None,
                    "department_name": dept_name,
                    "held_since": since_dt.isoformat(),
                    "held_seconds": seconds,
                    "held_for": humanize(seconds),
                    "is_overdue": doc.is_overdue,
                }
            )
        avg_ack = func.avg(self._seconds(Movement.moved_at, Movement.acknowledged_at))
        slow = self.db.execute(
            select(Movement.to_department_id, Department.name, avg_ack.label("avg_ack"), func.count())
            .join(Department, Department.id == Movement.to_department_id)
            .where(
                Movement.organization_id == self.tenant.organization_id,
                Movement.status == MovementStatus.ACKNOWLEDGED,
                Movement.document_id.in_(self._scope()),
            )
            .group_by(Movement.to_department_id, Department.name)
            .order_by(avg_ack.desc())
            .limit(5)
        ).all()
        slowest = [
            {
                "department_id": str(d),
                "department_name": name,
                "avg_time_to_acknowledge_seconds": _round(a),
                "avg_time_to_acknowledge": humanize(_round(a)),
                "acknowledged_transfers": n,
            }
            for d, name, a, n in slow
        ]
        return {"longest_held": longest, "slowest_acknowledging_departments": slowest}

    # ---------- /my ----------
    def my(self) -> dict:
        visible = DocumentRepository(self.db, self.tenant).visible_query(self.user)
        mine = visible.where(Document.current_holder_id == self.user.id)

        def count(stmt) -> int:
            return self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0

        def items(stmt) -> list[dict]:
            docs = self.db.scalars(stmt.order_by(Document.due_date.is_(None), Document.due_date).limit(10))
            return [_brief(d) for d in docs]

        pending = (
            select(Movement.document_id)
            .where(
                Movement.organization_id == self.tenant.organization_id,
                Movement.to_user_id == self.user.id,
                Movement.status == MovementStatus.PENDING,
            )
            .scalar_subquery()
        )
        pending_docs = visible.where(Document.id.in_(pending))
        overdue = mine.where(Document.is_overdue)
        return {
            "holding": count(mine),
            "pending_for_me": count(pending_docs),
            "my_overdue": count(overdue),
            "holding_items": items(mine),
            "pending_items": items(pending_docs),
            "overdue_items": items(overdue),
        }


def _round(value) -> int | None:
    return None if value is None else int(round(float(value)))


def _brief(doc: Document) -> dict:
    return {
        "id": str(doc.id),
        "tracking_number": doc.tracking_number,
        "title": doc.title,
        "status": DocumentStatus(doc.status).value,
        "due_date": doc.due_date.isoformat() if isinstance(doc.due_date, date) else None,
        "is_overdue": doc.is_overdue,
    }
