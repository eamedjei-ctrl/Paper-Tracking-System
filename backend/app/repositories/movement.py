"""Database access for movements (transfers)."""

import uuid

from sqlalchemy import select

from app.models.department import Department
from app.models.document import Document
from app.models.enums import MovementStatus
from app.models.movement import Movement
from app.models.user import User
from app.repositories.base import TenantRepository
from app.repositories.document import DocumentRepository


class MovementRepository(TenantRepository[Movement]):
    model = Movement
    not_found_message = "Transfer not found"

    def history(self, document_id: uuid.UUID) -> list[Movement]:
        """Every movement of one document, oldest first."""
        stmt = self.query().where(Movement.document_id == document_id).order_by(Movement.moved_at, Movement.id)
        return list(self.db.scalars(stmt))

    def page_visible(self, user: User, *, filters: tuple, page: int, size: int) -> tuple[list[Movement], int]:
        """Movements matching `filters` whose DOCUMENT this user may see (same visibility rules)."""
        visible_docs = DocumentRepository(self.db, self.tenant).visible_query(user).with_only_columns(Document.id)
        return self.list_page(
            page=page,
            size=size,
            filters=(*filters, Movement.document_id.in_(visible_docs)),
            order_by=Movement.moved_at.desc(),
        )

    def pending_for(self, user: User, page: int, size: int):
        return self.page_visible(
            user,
            filters=(Movement.to_user_id == user.id, Movement.status == MovementStatus.PENDING),
            page=page,
            size=size,
        )

    def sent_by(self, user: User, page: int, size: int):
        return self.page_visible(
            user,
            filters=(Movement.moved_by == user.id, Movement.status == MovementStatus.PENDING),
            page=page,
            size=size,
        )

    # ---- names for display (includes deleted users/departments, so old history still shows names) ----
    def user_names(self, ids: set) -> dict[uuid.UUID, str]:
        ids = {i for i in ids if i}
        if not ids:
            return {}
        stmt = select(User.id, User.full_name).where(
            User.organization_id == self.tenant.organization_id, User.id.in_(ids)
        )
        return dict(self.db.execute(stmt).all())

    def department_names(self, ids: set) -> dict[uuid.UUID, str]:
        ids = {i for i in ids if i}
        if not ids:
            return {}
        stmt = select(Department.id, Department.name).where(
            Department.organization_id == self.tenant.organization_id, Department.id.in_(ids)
        )
        return dict(self.db.execute(stmt).all())

    def documents(self, ids: set) -> dict[uuid.UUID, Document]:
        stmt = select(Document).where(Document.organization_id == self.tenant.organization_id, Document.id.in_(ids))
        return {d.id: d for d in self.db.scalars(stmt)}
