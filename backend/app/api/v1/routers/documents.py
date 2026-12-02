"""/api/v1/documents : create, find, view, edit and move documents through their statuses.

Status values: received, in_review, approved, rejected, archived (lowercase).
"""

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user, require_role
from app.core.tenancy import Tenant, get_tenant
from app.db.session import get_db
from app.models.enums import DocumentPriority, DocumentStatus
from app.models.user import User
from app.repositories.audit_log import AuditLogRepository
from app.schemas.audit import AuditLogOut
from app.schemas.common import Page, PageParams
from app.schemas.document import (
    DocumentCreate,
    DocumentDetailOut,
    DocumentOut,
    DocumentSort,
    DocumentUpdate,
    StatusChange,
)
from app.schemas.movement import MovementOut, TransferRequest
from app.services.document import DocumentFilters, DocumentService
from app.services.movement import MovementService

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", response_model=DocumentOut, status_code=201)
def create_document(
    data: DocumentCreate,
    me: User = Depends(require_role("staff")),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """Log a new document. You become its holder; it gets the next tracking number; status = received."""
    return DocumentService(db, tenant).create(me, data)


@router.get("", response_model=Page[DocumentOut])
def list_documents(
    q: str | None = Query(None, description="Search title, description, tracking number and remarks"),
    status: list[DocumentStatus] = Query([], description="Repeat for several: status=received&status=in_review"),
    priority: list[DocumentPriority] = Query([]),
    department_id: list[uuid.UUID] = Query([], description="Current department (repeatable)"),
    holder_id: list[uuid.UUID] = Query([], description="Current holder (repeatable)"),
    document_type: list[str] = Query([]),
    created_by: list[uuid.UUID] = Query([]),
    created_from: date | None = Query(None, description="Created on or after this day (YYYY-MM-DD)"),
    created_to: date | None = Query(None, description="Created on or before this day (YYYY-MM-DD)"),
    due_from: date | None = Query(None, description="Due on or after this day"),
    due_to: date | None = Query(None, description="Due on or before this day"),
    overdue: bool | None = Query(None, description="true = only overdue documents"),
    has_attachments: bool | None = None,
    is_confidential: bool | None = None,
    pending_transfer: bool | None = Query(None, description="true = a transfer is waiting to be acknowledged"),
    held_by_me: bool | None = Query(None, description="true = documents you currently hold"),
    my_department: bool | None = Query(None, description="true = documents currently in your department"),
    sort: DocumentSort = Query(DocumentSort.CREATED_AT_DESC, description="Newest first by default"),
    params: PageParams = Depends(),
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """Search and filter. Filters combine with AND; repeated values of one filter mean OR."""
    filters = DocumentFilters(
        q=q,
        status=status,
        priority=priority,
        department_id=department_id,
        holder_id=holder_id,
        document_type=document_type,
        created_by=created_by,
        created_from=created_from,
        created_to=created_to,
        due_from=due_from,
        due_to=due_to,
        overdue=overdue,
        has_attachments=has_attachments,
        is_confidential=is_confidential,
        pending_transfer=pending_transfer,
        held_by_me=held_by_me,
        my_department=my_department,
    )
    items, total = DocumentService(db, tenant).list(me, filters, sort, params.page, params.size)
    return Page(items=items, total=total, page=params.page, size=params.size)


# Declared before "/{document_id}" so "by-tracking" is never mistaken for an id.
@router.get("/by-tracking/{tracking_number}", response_model=DocumentOut)
def get_by_tracking_number(
    tracking_number: str,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """Look a document up by its tracking number (upper/lower case doesn't matter)."""
    return DocumentService(db, tenant).get_by_tracking(me, tracking_number)


@router.get("/{document_id}", response_model=DocumentDetailOut)
def get_document(
    document_id: uuid.UUID,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """The document plus its full movement history (oldest first)."""
    doc = DocumentService(db, tenant).get(me, document_id)
    history = MovementService(db, tenant).history(me, document_id)
    return DocumentDetailOut(**DocumentOut.model_validate(doc).model_dump(), movements=history)


@router.patch("/{document_id}", response_model=DocumentOut)
def update_document(
    document_id: uuid.UUID,
    data: DocumentUpdate,
    me: User = Depends(require_role("staff")),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """Edit details. Only the creator, the current holder or an admin. Archived documents are locked."""
    return DocumentService(db, tenant).update(me, document_id, data)


@router.patch("/{document_id}/status", response_model=DocumentOut)
def change_status(
    document_id: uuid.UUID,
    data: StatusChange,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """Move the document to its next status. Only the current holder or an admin.
    Allowed: received→in_review, in_review→approved|rejected, rejected→in_review|archived, approved→archived."""
    return DocumentService(db, tenant).change_status(me, document_id, data)


@router.delete("/{document_id}", status_code=204)
def delete_document(
    document_id: uuid.UUID,
    me: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """Soft delete (admins and owners only)."""
    DocumentService(db, tenant).delete(me, document_id)
    return Response(status_code=204)


# ---------- Phase 4: transfers, history, audit ----------


@router.post("/{document_id}/transfer", response_model=MovementOut, status_code=201)
def transfer_document(
    document_id: uuid.UUID,
    data: TransferRequest,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """Send the document to someone. Only the current holder or an admin.
    The holder does NOT change yet: it changes when the recipient acknowledges."""
    service = MovementService(db, tenant)
    return service.to_out([service.transfer(me, document_id, data)])[0]


@router.get("/{document_id}/movements", response_model=list[MovementOut])
def movement_history(
    document_id: uuid.UUID,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """Every hand-over of this document, oldest first, with names and times."""
    return MovementService(db, tenant).history(me, document_id)


@router.get("/{document_id}/audit", response_model=Page[AuditLogOut])
def document_audit(
    document_id: uuid.UUID,
    params: PageParams = Depends(),
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """Everything that happened to this document (oldest first). Anyone who may see the
    document may see its history; confidential rules apply exactly as for the document."""
    DocumentService(db, tenant).get(me, document_id)  # 404 if you may not see the document
    items, total = AuditLogRepository(db, tenant).for_document(document_id, params.page, params.size)
    return Page(items=items, total=total, page=params.page, size=params.size)
