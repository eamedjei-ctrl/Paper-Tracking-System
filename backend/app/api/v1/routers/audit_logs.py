"""/api/v1/audit-logs : the organization's history of who did what (admins and owners).

READ ONLY on purpose: there are no POST/PATCH/PUT/DELETE endpoints. Entries are written by the
app itself (app/services/audit.py) and can never be changed or removed.
"""

import uuid
from datetime import date, datetime, time

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.permissions import require_role
from app.core.tenancy import Tenant, get_tenant
from app.db.base import utcnow
from app.db.session import get_db
from app.repositories.audit_log import AuditLogRepository
from app.schemas.audit import AuditLogOut
from app.schemas.common import Page, PageParams

router = APIRouter(prefix="/audit-logs", tags=["audit log"])


@router.get("", response_model=Page[AuditLogOut], dependencies=[Depends(require_role("admin"))])
def list_audit_logs(
    user_id: uuid.UUID | None = None,
    action: str | None = Query(None, description='e.g. "movement.acknowledged" or "user.login"'),
    entity_type: str | None = Query(None, description="document, movement, department, user, invitation"),
    entity_id: uuid.UUID | None = None,
    date_from: date | None = Query(None, description="On or after this day (YYYY-MM-DD, UTC)"),
    date_to: date | None = Query(None, description="On or before this day (YYYY-MM-DD, UTC)"),
    params: PageParams = Depends(),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """Newest first."""
    tz = utcnow().tzinfo
    items, total = AuditLogRepository(db, tenant).search(
        page=params.page,
        size=params.size,
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        date_from=datetime.combine(date_from, time.min, tz) if date_from else None,
        date_to=datetime.combine(date_to, time.max, tz) if date_to else None,
    )
    return Page(items=items, total=total, page=params.page, size=params.size)
