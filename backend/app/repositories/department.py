"""Database access for departments."""

import uuid

from sqlalchemy import func, select

from app.models.department import Department
from app.models.document import Document
from app.models.enums import DocumentStatus
from app.repositories.base import TenantRepository


class DepartmentRepository(TenantRepository[Department]):
    """Departments of ONE organization (filtering is automatic, see base.py)."""

    model = Department
    not_found_message = "Department not found"

    def name_taken(self, name: str, *, except_id: uuid.UUID | None = None) -> bool:
        """Is there another live department with this name (ignoring upper/lower case)?"""
        stmt = self.query().where(func.lower(Department.name) == name.strip().lower())
        if except_id is not None:
            stmt = stmt.where(Department.id != except_id)
        return self.db.scalar(select(func.count()).select_from(stmt.subquery())) > 0

    def count_active_documents(self, department_id: uuid.UUID) -> int:
        """Documents currently in this department that aren't deleted or archived."""
        stmt = select(func.count()).where(
            Document.organization_id == self.tenant.organization_id,
            Document.current_department_id == department_id,
            Document.deleted_at.is_(None),
            Document.status != DocumentStatus.ARCHIVED,
        )
        return self.db.scalar(stmt) or 0
