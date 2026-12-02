"""Reading the audit log (writing happens only through app/services/audit.py: log_action)."""

import uuid
from datetime import datetime

from sqlalchemy import and_, or_, select

from app.models.audit_log import AuditLog
from app.models.movement import Movement
from app.repositories.base import TenantRepository


class AuditLogRepository(TenantRepository[AuditLog]):
    model = AuditLog
    not_found_message = "Audit entry not found"

    def search(
        self,
        *,
        page: int,
        size: int,
        user_id: uuid.UUID | None = None,
        action: str | None = None,
        entity_type: str | None = None,
        entity_id: uuid.UUID | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ):
        filters = []
        if user_id:
            filters.append(AuditLog.user_id == user_id)
        if action:
            filters.append(AuditLog.action == action)
        if entity_type:
            filters.append(AuditLog.entity_type == entity_type)
        if entity_id:
            filters.append(AuditLog.entity_id == entity_id)
        if date_from:
            filters.append(AuditLog.created_at >= date_from)
        if date_to:
            filters.append(AuditLog.created_at <= date_to)
        return self.list_page(page=page, size=size, filters=tuple(filters), order_by=AuditLog.created_at.desc())

    def for_document(self, document_id: uuid.UUID, page: int, size: int):
        """Everything that happened to one document: its own entries + its transfers' entries."""
        movement_ids = select(Movement.id).where(
            Movement.organization_id == self.tenant.organization_id, Movement.document_id == document_id
        )
        about_document = or_(
            and_(AuditLog.entity_type == "document", AuditLog.entity_id == document_id),
            and_(AuditLog.entity_type == "movement", AuditLog.entity_id.in_(movement_ids)),
        )
        return self.list_page(page=page, size=size, filters=(about_document,), order_by=AuditLog.created_at.asc())
