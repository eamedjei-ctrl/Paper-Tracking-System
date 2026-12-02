"""Database access for documents, including WHO MAY SEE WHICH DOCUMENT.

Visibility rules live in ONE place: `visible_query(user)`. Every read (list, get by id,
get by tracking number, and the lookups before edit/status/delete) starts from it, so no
endpoint can forget a rule. A document you may not see behaves exactly like a missing one (404).

The rules, on top of tenant isolation + hiding deleted documents (from TenantRepository):
1. Viewers only see documents currently in THEIR department (no department = see nothing).
2. Confidential documents are visible only to: the current holder, the creator, the head of
   the document's CURRENT department (agreed decision #7), admins and owners.
3. (Phase 4) Whoever a document is being transferred to (a PENDING transfer) may always see it,
   so they can check what they are about to receive before acknowledging or rejecting it.
"""

import uuid

from sqlalchemy import Select, func, or_, select

from app.core.exceptions import NotFound
from app.core.permissions import has_role
from app.models.department import Department
from app.models.document import Document
from app.models.enums import MovementStatus, UserRole
from app.models.movement import Movement
from app.models.user import User
from app.repositories.base import TenantRepository


class DocumentRepository(TenantRepository[Document]):
    model = Document
    not_found_message = "Document not found"

    def visible_query(self, user: User) -> Select:
        stmt = self.query()  # already: this organization only, not deleted

        # Rule 3: "this document is on its way to me" (checked inside rules 1 and 2).
        being_sent_to_me = Document.pending_movement_id.in_(
            select(Movement.id).where(
                Movement.organization_id == self.tenant.organization_id,
                Movement.to_user_id == user.id,
                Movement.status == MovementStatus.PENDING,
            )
        )

        # Rule 1: viewers are limited to their own department.
        if user.role == UserRole.VIEWER:
            if user.department_id is None:
                return stmt.where(being_sent_to_me)  # no department -> only what's sent to them
            stmt = stmt.where(or_(Document.current_department_id == user.department_id, being_sent_to_me))

        # Rule 2: confidential documents (admins and owners see everything).
        if not has_role(user, UserRole.ADMIN):
            departments_i_head = select(Department.id).where(
                Department.organization_id == self.tenant.organization_id,
                Department.head_user_id == user.id,
                Department.deleted_at.is_(None),
            )
            stmt = stmt.where(
                or_(
                    Document.is_confidential.is_(False),
                    Document.current_holder_id == user.id,
                    Document.created_by == user.id,
                    Document.current_department_id.in_(departments_i_head),
                    being_sent_to_me,
                )
            )
        return stmt

    def get_visible_or_404(self, user: User, document_id: uuid.UUID) -> Document:
        doc = self.db.scalars(self.visible_query(user).where(Document.id == document_id)).first()
        if doc is None:
            raise NotFound(self.not_found_message)
        return doc

    def get_visible_by_tracking_or_404(self, user: User, tracking_number: str) -> Document:
        stmt = self.visible_query(user).where(func.upper(Document.tracking_number) == tracking_number.strip().upper())
        doc = self.db.scalars(stmt).first()
        if doc is None:
            raise NotFound(self.not_found_message)
        return doc

    def list_visible(self, user: User, *, filters: list, order_by: list, page: int, size: int):
        """Return (items, total) for one page of the documents this user may see."""
        stmt = self.visible_query(user).where(*filters)
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        items = list(self.db.scalars(stmt.order_by(*order_by).offset((page - 1) * size).limit(size)))
        return items, total
