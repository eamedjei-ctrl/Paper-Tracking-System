"""Business rules for documents: create, list/search, view, edit, change status, delete.

Who may see a document is decided in ONE place: DocumentRepository.visible_query().
Every method here loads documents through it, so a hidden document is simply "not found".
"""

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, time

from sqlalchemy import case, exists, false, func, literal_column, or_
from sqlalchemy.orm import Session

from app.core.exceptions import Conflict, Forbidden
from app.core.permissions import has_role
from app.core.tenancy import Tenant
from app.db.base import utcnow
from app.models.attachment import Attachment
from app.models.audit_log import AuditLog
from app.models.document import Document, search_vector_sql
from app.models.enums import PRIORITY_RANK, DocumentPriority, DocumentStatus, UserRole
from app.models.movement import Movement
from app.models.organization import Organization
from app.models.user import User
from app.repositories.department import DepartmentRepository
from app.repositories.document import DocumentRepository
from app.schemas.document import DocumentCreate, DocumentSort, DocumentUpdate, StatusChange
from app.services import usage
from app.services.audit import jsonable, log_action
from app.services.status import check_transition
from app.services.tracking import next_tracking_number


@dataclass
class DocumentFilters:
    """Everything the list endpoint can filter on (all optional)."""

    q: str | None = None  # search text
    # Lists = "any of these values" (e.g. status=received&status=in_review). Empty = no filter.
    status: list[DocumentStatus] = field(default_factory=list)
    priority: list[DocumentPriority] = field(default_factory=list)
    department_id: list[uuid.UUID] = field(default_factory=list)
    holder_id: list[uuid.UUID] = field(default_factory=list)
    document_type: list[str] = field(default_factory=list)
    created_by: list[uuid.UUID] = field(default_factory=list)
    created_from: date | None = None
    created_to: date | None = None
    due_from: date | None = None
    due_to: date | None = None
    overdue: bool | None = None
    # Phase 5 yes/no filters (None = don't care)
    has_attachments: bool | None = None
    is_confidential: bool | None = None
    pending_transfer: bool | None = None
    held_by_me: bool | None = None  # true = documents I hold; false = documents I don't hold
    my_department: bool | None = None  # true = documents currently in my department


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
        usage.bump(self.db, self.tenant.organization_id, documents_created=1)  # monthly counter (Phase 7 limits)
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
            conditions.append(self._search_condition(f.q.strip()))
        # "any of" filters
        if f.status:
            conditions.append(Document.status.in_(f.status))
        if f.priority:
            conditions.append(Document.priority.in_(f.priority))
        if f.department_id:
            conditions.append(Document.current_department_id.in_(f.department_id))
        if f.holder_id:
            conditions.append(Document.current_holder_id.in_(f.holder_id))
        if f.created_by:
            conditions.append(Document.created_by.in_(f.created_by))
        if f.document_type:
            types = [t.strip().lower() for t in f.document_type if t.strip()]
            conditions.append(func.lower(Document.document_type).in_(types))
        if f.created_from:
            conditions.append(Document.created_at >= datetime.combine(f.created_from, time.min, utcnow().tzinfo))
        if f.created_to:  # inclusive: the whole of that day
            conditions.append(Document.created_at <= datetime.combine(f.created_to, time.max, utcnow().tzinfo))
        if f.due_from:
            conditions.append(Document.due_date >= f.due_from)
        if f.due_to:
            conditions.append(Document.due_date <= f.due_to)
        if f.overdue is not None:
            conditions.append(Document.is_overdue if f.overdue else ~Document.is_overdue)
        if f.has_attachments is not None:
            has_file = exists().where(Attachment.document_id == Document.id, Attachment.deleted_at.is_(None))
            conditions.append(has_file if f.has_attachments else ~has_file)
        if f.is_confidential is not None:
            conditions.append(Document.is_confidential.is_(f.is_confidential))
        if f.pending_transfer is not None:
            pending = Document.pending_movement_id.is_not(None)
            conditions.append(pending if f.pending_transfer else ~pending)
        if f.held_by_me is not None:
            mine = Document.current_holder_id == actor.id
            conditions.append(mine if f.held_by_me else or_(~mine, Document.current_holder_id.is_(None)))
        if f.my_department is True:
            # no department -> nothing is "in my department"
            conditions.append(Document.current_department_id == actor.department_id if actor.department_id else false())

        # Tie-breaker on id keeps page order stable when two values are equal.
        order_by = [*_SORTS[sort], Document.created_at.desc(), Document.id]
        return self.documents.list_visible(actor, filters=conditions, order_by=order_by, page=page, size=size)

    def _search_condition(self, q: str):
        """Search title, description, tracking number AND remarks (transfer + status-change remarks).

        PostgreSQL: real full-text search ("contract signed" finds documents containing both
        words, in any order) using the GIN index, plus a "contains" match so part of a word or
        tracking number ("2026-004") still works. SQLite (tests): "contains" only.
        """
        contains = [
            Document.title.icontains(q, autoescape=True),
            Document.tracking_number.icontains(q, autoescape=True),
            Document.description.icontains(q, autoescape=True),
            # remarks written when the document was transferred...
            exists().where(Movement.document_id == Document.id, Movement.remarks.icontains(q, autoescape=True)),
            # ...or when its status was changed (stored in the audit log)
            exists().where(
                AuditLog.organization_id == self.tenant.organization_id,
                AuditLog.entity_type == "document",
                AuditLog.entity_id == Document.id,
                AuditLog.action == "document.status_changed",
                AuditLog.details["remarks"].as_string().icontains(q, autoescape=True),
            ),
        ]
        if self.db.get_bind().dialect.name == "postgresql":
            query = func.websearch_to_tsquery(literal_column("'simple'"), q)
            contains.append(search_vector_sql().op("@@")(query))
        return or_(*contains)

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
        for name, value in changes.items():
            setattr(doc, name, value)
        self._audit(actor, "document.updated", doc, {"before": before, "after": jsonable(changes)})
        self.db.commit()
        return doc

    def change_status(self, actor: User, document_id: uuid.UUID, data: StatusChange) -> Document:
        doc = self.documents.get_visible_or_404(actor, document_id)
        if not (has_role(actor, UserRole.ADMIN) or actor.id == doc.current_holder_id):
            raise Forbidden("Only the current holder or an admin can change the status")
        old = DocumentStatus(doc.status)
        check_transition(old, data.status)  # 400 if the move isn't allowed
        if data.status == DocumentStatus.ARCHIVED and doc.pending_movement_id is not None:
            raise Conflict(
                "This document has a transfer waiting to be acknowledged. Cancel the pending transfer first.",
                code="transfer_pending",
            )
        doc.status = data.status
        self._audit(
            actor, "document.status_changed", doc, {"from": old.value, "to": data.status.value, "remarks": data.remarks}
        )
        self.db.commit()
        return doc

    def delete(self, actor: User, document_id: uuid.UUID) -> None:
        doc = self.documents.get_visible_or_404(actor, document_id)
        if doc.pending_movement_id is not None:
            raise Conflict(
                "This document has a transfer waiting to be acknowledged. Cancel the pending transfer first.",
                code="transfer_pending",
            )
        doc.deleted_at = utcnow()  # soft delete: the row stays for history
        self._audit(actor, "document.deleted", doc, {"title": doc.title})
        self.db.commit()
