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
from app.schemas.common import Page, PageParams
from app.schemas.document import DocumentCreate, DocumentOut, DocumentSort, DocumentUpdate, StatusChange
from app.services.document import DocumentFilters, DocumentService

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
    q: str | None = Query(None, description="Search title, tracking number and description"),
    status: DocumentStatus | None = None,
    priority: DocumentPriority | None = None,
    department_id: uuid.UUID | None = None,
    holder_id: uuid.UUID | None = None,
    document_type: str | None = None,
    created_from: date | None = Query(None, description="Created on or after this day (YYYY-MM-DD)"),
    created_to: date | None = Query(None, description="Created on or before this day (YYYY-MM-DD)"),
    overdue: bool | None = Query(None, description="true = only overdue documents"),
    sort: DocumentSort = Query(DocumentSort.CREATED_AT_DESC, description="Newest first by default"),
    params: PageParams = Depends(),
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    filters = DocumentFilters(
        q=q,
        status=status,
        priority=priority,
        department_id=department_id,
        holder_id=holder_id,
        document_type=document_type,
        created_from=created_from,
        created_to=created_to,
        overdue=overdue,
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


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(
    document_id: uuid.UUID,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    return DocumentService(db, tenant).get(me, document_id)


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
