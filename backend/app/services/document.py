"""Business rules for documents: create, list/search, view, edit, change status, delete.

Who may see a document is decided in ONE place: DocumentRepository.visible_query().
Every method here loads documents through it, so a hidden document is simply "not found".
"""

import uuid
from dataclasses import dataclass
from datetime import date, datetime, time

from sqlalchemy import case, or_
from sqlalchemy.orm import Session

from app.core.exceptions import Conflict, Forbidden
from app.core.permissions import has_role
from app.core.tenancy import Tenant
from app.db.base import utcnow
from app.models.document import Document
from app.models.enums import PRIORITY_RANK, DocumentPriority, DocumentStatus, UserRole
from app.models.organization import Organization
from app.models.user import User
from app.repositories.department import DepartmentRepository
from app.repositories.document import DocumentRepository
from app.schemas.document import DocumentCreate, DocumentSort, DocumentUpdate, StatusChange
from app.services.audit import jsonable, log_action
from app.services.status import check_transition
from app.services.tracking import next_tracking_number


@dataclass
class DocumentFilters:
    """Everything the list endpoint can filter on (all optional)."""

    q: str | None = None  # search text
    status: DocumentStatus | None = None
    priority: DocumentPriority | None = None
    department_id: uuid.UUID | None = None
    holder_id: uuid.UUID | None = None
    document_type: str | None = None
    created_from: date | None = None
    created_to: date | None = None
    overdue: bool | None = None


# urgent=3 ... low=0, as SQL, so the database can sort by it.
_priority_rank_sql = case({p.value: rank for p, rank in PRIORITY_RANK.items()}, value=Document.priority)

_SORTS = {
    DocumentSort.CREATED_AT: [Document.created_at.asc()],
    DocumentSort.CREATED_AT_DESC: [Document.created_at.desc()],
    # Documents without a due date go last either way.
    DocumentSort.DUE_DATE: [Document.due_date.is_(None), Document.due_date.asc()],
    DocumentSort.DUE_DATE_DESC: [Document.due_date.is_(None), Document.due_date.desc()],
    DocumentSort.PRIORITY: [_priority_rank_sql.asc()],
    DocumentSort.PRIORITY_DESC: [_priority_rank_sql.desc()],
}


class DocumentService:
    def __init__(self, db: Session, tenant: Tenant):
        self.db = db
        self.tenant = tenant
        self.documents = DocumentRepository(db, tenant)
        self.departments = DepartmentRepository(db, tenant)

    def _audit(self, actor: User, action: str, doc: Document, details: dict) -> None:
        log_action(
            self.db,
            organization_id=self.tenant.organization_id,
            user_id=actor.id,
            action=action,
            entity_type="document",
            entity_id=doc.id,
            details={"tracking_number": doc.tracking_number, **details},
        )

    # ---------- create ----------
    def create(self, actor: User, data: DocumentCreate) -> Document:
        if data.department_id is not None:
            self.departments.get_or_404(data.department_id)  # must belong to this organization
            department_id = data.department_id
        else:
            department_id = actor.department_id  # default: the creator's own department

        organization = self.db.get(Organization, self.tenant.organization_id)
        # Reserves the number and LOCKS the counter until the commit below (see tracking.py).
        tracking_number = next_tracking_number(self.db, organization)
        doc = self.documents.add(
            Document(
                tracking_number=tracking_number,
                title=data.title.strip(),
                description=data.description,
                document_type=data.document_type,
                priority=data.priority,
                is_confidential=data.is_confidential,
                due_date=data.due_date,
                status=DocumentStatus.RECEIVED,
                created_by=actor.id,
                current_holder_id=actor.id,  # whoever logs it in holds it first
                current_department_id=department_id,
            )
        )
        self._audit(actor, "document.created", doc, {"title": doc.title, "status": doc.status.value})
        self.db.commit()  # document + counter + audit row saved together; releases the lock
        return doc

    # ---------- read ----------
    def get(self, actor: User, document_id: uuid.UUID) -> Document:
        return self.documents.get_visible_or_404(actor, document_id)

    def get_by_tracking(self, actor: User, tracking_number: str) -> Document:
        return self.documents.get_visible_by_tracking_or_404(actor, tracking_number)

    def list(self, actor: User, f: DocumentFilters, sort: DocumentSort, page: int, size: int):
        conditions = []
        if f.q and f.q.strip():
            q = f.q.strip()
            # icontains = case-insensitive "contains"; autoescape treats % and _ as normal characters
            conditions.append(
                or_(
                    Document.title.icontains(q, autoescape=True),
                    Document.tracking_number.icontains(q, autoescape=True),
                    Document.description.icontains(q, autoescape=True),
                )
            )
        if f.status:
            conditions.append(Document.status == f.status)
        if f.priority:
            conditions.append(Document.priority == f.priority)
        if f.department_id:
            conditions.append(Document.current_department_id == f.department_id)
        if f.holder_id:
            conditions.append(Document.current_holder_id == f.holder_id)
        if f.document_type:
            conditions.append(Document.document_type.ilike(f.document_type.strip()))
        if f.created_from:
            conditions.append(Document.created_at >= datetime.combine(f.created_from, time.min, utcnow().tzinfo))
        if f.created_to:  # inclusive: the whole of that day
            conditions.append(Document.created_at <= datetime.combine(f.created_to, time.max, utcnow().tzinfo))
        if f.overdue is True:
            conditions.append(Document.is_overdue)
        elif f.overdue is False:
            conditions.append(~Document.is_overdue)

        # Tie-breaker on id keeps page order stable when two values are equal.
        order_by = [*_SORTS[sort], Document.created_at.desc(), Document.id]
        return self.documents.list_visible(actor, filters=conditions, order_by=order_by, page=page, size=size)

    # ---------- edit ----------
    def update(self, actor: User, document_id: uuid.UUID, data: DocumentUpdate) -> Document:
        doc = self.documents.get_visible_or_404(actor, document_id)
        if not (has_role(actor, UserRole.ADMIN) or actor.id in (doc.created_by, doc.current_holder_id)):
            raise Forbidden("Only the creator, the current holder or an admin can edit this document")
        if doc.status == DocumentStatus.ARCHIVED:
            raise Conflict("Archived documents can't be edited", code="document_archived")
        changes = data.model_dump(exclude_unset=True)
        for required in ("title", "priority"):  # these can't be emptied
            if changes.get(required, "") is None:
                changes.pop(required)
        before = jsonable({k: getattr(doc, k) for k in changes})
        for field, value in changes.items():
            setattr(doc, field, value)
        self._audit(actor, "document.updated", doc, {"before": before, "after": jsonable(changes)})
        self.db.commit()
        return doc

    def change_status(self, actor: User, document_id: uuid.UUID, data: StatusChange) -> Document:
        doc = self.documents.get_visible_or_404(actor, document_id)
        if not (has_role(actor, UserRole.ADMIN) or actor.id == doc.current_holder_id):
            raise Forbidden("Only the current holder or an admin can change the status")
        old = DocumentStatus(doc.status)
        check_transition(old, data.status)  # 400 if the move isn't allowed
        doc.status = data.status
        self._audit(
            actor, "document.status_changed", doc, {"from": old.value, "to": data.status.value, "remarks": data.remarks}
        )
        self.db.commit()
        return doc

    def delete(self, actor: User, document_id: uuid.UUID) -> None:
        doc = self.documents.get_visible_or_404(actor, document_id)
        doc.deleted_at = utcnow()  # soft delete: the row stays for history
        self._audit(actor, "document.deleted", doc, {"title": doc.title})
        self.db.commit()
