"""/api/v1/dashboard : numbers for managers.

Admins/owners see the whole organization; staff and viewers see only their own department.
/recent-activity is admins/owners only. Times are given in seconds AND as text ("2h 5m").
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.permissions import get_current_user, require_role
from app.core.tenancy import Tenant, get_tenant
from app.db.session import get_db
from app.models.user import User
from app.repositories.audit_log import AuditLogRepository
from app.schemas.audit import AuditLogOut
from app.services.dashboard import DashboardService

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


def _service(
    me: User = Depends(get_current_user), db: Session = Depends(get_db), tenant: Tenant = Depends(get_tenant)
) -> DashboardService:
    return DashboardService(db, tenant, me)


@router.get("/summary")
def summary(service: DashboardService = Depends(_service)):
    """Totals by status, overdue, waiting for acknowledgement, created this week / month."""
    return service.summary()


@router.get("/by-department")
def by_department(service: DashboardService = Depends(_service)):
    """Per department: documents held, overdue, average processing time and time to acknowledge."""
    return service.by_department()


@router.get("/trends")
def trends(
    period: str = Query("30d", pattern=r"^\d{1,3}d$", description="Number of days, e.g. 7d, 30d, 90d (max 365d)"),
    service: DashboardService = Depends(_service),
):
    """Documents created and completed (approved/rejected) per day, oldest day first."""
    days = int(period[:-1])
    if not 1 <= days <= 365:
        raise AppError("period must be between 1d and 365d", code="invalid_period")
    return service.trends(days)


@router.get("/bottlenecks")
def bottlenecks(service: DashboardService = Depends(_service)):
    """The 10 active documents held longest without moving, and the slowest departments to acknowledge."""
    return service.bottlenecks()


@router.get("/my")
def my_items(service: DashboardService = Depends(_service)):
    """What I hold, what is waiting for my acknowledgement, and my overdue documents."""
    return service.my()


@router.get("/recent-activity", response_model=list[AuditLogOut], dependencies=[Depends(require_role("admin"))])
def recent_activity(db: Session = Depends(get_db), tenant: Tenant = Depends(get_tenant)):
    """The last 20 things that happened in the organization, with names."""
    items, _ = AuditLogRepository(db, tenant).search(page=1, size=20)
    return items
