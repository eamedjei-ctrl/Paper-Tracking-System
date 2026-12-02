"""Business rules for departments."""

import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import Conflict
from app.core.tenancy import Tenant
from app.db.base import utcnow
from app.models.department import Department
from app.models.user import User
from app.repositories.department import DepartmentRepository
from app.repositories.user import UserRepository
from app.schemas.department import DepartmentCreate, DepartmentUpdate
from app.services.audit import jsonable, log_action


class DepartmentService:
    def __init__(self, db: Session, tenant: Tenant):
        self.db = db
        self.tenant = tenant
        self.departments = DepartmentRepository(db, tenant)  # tenant-scoped
        self.users = UserRepository(db, tenant)

    def _check_name(self, name: str, except_id: uuid.UUID | None = None) -> None:
        if self.departments.name_taken(name, except_id=except_id):
            raise Conflict(f"A department called '{name.strip()}' already exists", code="department_name_taken")

    def _check_head(self, head_user_id: uuid.UUID | None) -> None:
        # The head must be a user of THIS organization. Users of other organizations are
        # invisible to UserRepository, so they get the same 404 as a user that doesn't exist.
        if head_user_id is not None:
            self.users.get_or_404(head_user_id)

    def _audit(self, actor: User, action: str, dept: Department, details: dict) -> None:
        log_action(
            self.db,
            organization_id=self.tenant.organization_id,
            user_id=actor.id,
            action=action,
            entity_type="department",
            entity_id=dept.id,
            details=details,
        )

    def list(self, page: int, size: int) -> tuple[list[Department], int]:
        return self.departments.list_page(page=page, size=size, order_by=Department.name)

    def get(self, department_id: uuid.UUID) -> Department:
        return self.departments.get_or_404(department_id)

    def create(self, actor: User, data: DepartmentCreate) -> Department:
        self._check_name(data.name)
        self._check_head(data.head_user_id)
        dept = self.departments.add(Department(**{**data.model_dump(), "name": data.name.strip()}))
        self._audit(actor, "department.created", dept, {"name": dept.name})
        self.db.commit()  # the department and its audit row are saved together
        return dept

    def update(self, actor: User, department_id: uuid.UUID, data: DepartmentUpdate) -> Department:
        dept = self.departments.get_or_404(department_id)
        changes = data.model_dump(exclude_unset=True)
        if changes.get("name") is None:
            changes.pop("name", None)  # name can't be removed
        else:
            changes["name"] = changes["name"].strip()
            self._check_name(changes["name"], except_id=dept.id)
        if "head_user_id" in changes:
            self._check_head(changes["head_user_id"])
        before = jsonable({k: getattr(dept, k) for k in changes})
        for field, value in changes.items():
            setattr(dept, field, value)
        self._audit(actor, "department.updated", dept, {"before": before, "after": jsonable(changes)})
        self.db.commit()
        return dept

    def delete(self, actor: User, department_id: uuid.UUID) -> None:
        dept = self.departments.get_or_404(department_id)
        active = self.departments.count_active_documents(dept.id)
        if active:
            raise Conflict(
                f"This department still holds {active} active document(s). "
                "Move or archive them before deleting the department.",
                code="department_has_documents",
                details={"active_documents": active},
            )
        dept.deleted_at = utcnow()  # soft delete
        self._audit(actor, "department.deleted", dept, {"name": dept.name})
        self.db.commit()
