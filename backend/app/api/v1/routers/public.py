"""/api/v1/public/track/{tracking_number} : the PUBLIC tracking page (no login).

Anyone holding the paper (or scanning its QR code) can see where it is in the process.
What is shown is deliberately minimal (see PublicTracking below):
- NEVER staff names, NEVER remarks.
- Confidential documents: only tracking number, status and last update time.
- Organizations can switch this off (public_tracking_enabled = false) -> 404.
Rate limited (20 requests per minute per IP) so nobody can scan through all numbers quickly.
"""

from datetime import datetime

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import NotFound
from app.core.rate_limit import limiter
from app.db.session import get_db
from app.models.audit_log import AuditLog
from app.models.department import Department
from app.models.document import Document
from app.models.enums import DocumentStatus
from app.models.organization import Organization

router = APIRouter(prefix="/public", tags=["public tracking"])


class TimelineStep(BaseModel):
    status: DocumentStatus
    label: str  # "In Review"
    date: datetime


class PublicTracking(BaseModel):
    tracking_number: str
    status: DocumentStatus
    status_label: str
    last_updated: datetime
    is_confidential: bool
    # Left out (null) for confidential documents:
    title: str | None = None
    organization_name: str | None = None
    current_department: str | None = None
    timeline: list[TimelineStep] | None = None


def _label(status: str) -> str:
    return status.replace("_", " ").title()


@router.get("/track/{tracking_number}", response_model=PublicTracking, response_model_exclude_none=True)
@limiter.limit(lambda: get_settings().rate_limit_public_track)
def track(request: Request, tracking_number: str, db: Session = Depends(get_db)):
    number = tracking_number.strip().upper()
    row = db.execute(
        select(Document, Organization)
        .join(Organization, Organization.id == Document.organization_id)
        .where(
            func.upper(Document.tracking_number) == number,
            Document.deleted_at.is_(None),
            Organization.is_active.is_(True),
            Organization.public_tracking_enabled.is_(True),
        )
    ).first()
    if row is None:
        raise NotFound(
            f"We couldn't find a document with tracking number {number}. "
            "Please check the number on your receipt and try again.",
            code="tracking_not_found",
        )
    doc, org = row
    out = PublicTracking(
        tracking_number=doc.tracking_number,
        status=doc.status,
        status_label=_label(doc.status),
        last_updated=doc.updated_at,
        is_confidential=doc.is_confidential,
    )
    if doc.is_confidential:
        return out

    dept = db.get(Department, doc.current_department_id) if doc.current_department_id else None
    # Status history from the audit log: ONLY the date and the new status (no names, no remarks).
    changes = db.execute(
        select(AuditLog.created_at, AuditLog.details)
        .where(
            AuditLog.organization_id == org.id,
            AuditLog.entity_type == "document",
            AuditLog.entity_id == doc.id,
            AuditLog.action == "document.status_changed",
        )
        .order_by(AuditLog.created_at)
    ).all()
    timeline = [TimelineStep(status=DocumentStatus.RECEIVED, label="Received", date=doc.created_at)]
    timeline += [TimelineStep(status=d["to"], label=_label(d["to"]), date=at) for at, d in changes]
    out.title = doc.title
    out.organization_name = org.name
    out.current_department = dept.name if dept and dept.deleted_at is None else None
    out.timeline = timeline
    return out
