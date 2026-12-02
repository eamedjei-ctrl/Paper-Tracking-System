"""Database access for users."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.department import Department
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.base import TenantRepository


class UserRepository(TenantRepository[User]):
    """Users of ONE organization (the normal case)."""

    model = User
    not_found_message = "User not found"

    def count_active_owners(self) -> int:
        stmt = self.query().where(User.role == UserRole.OWNER, User.is_active.is_(True))
        return self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0

    def directory(self, *, page: int, size: int, q: str | None, department_id: uuid.UUID | None):
        """Active users of this organization with their department name, A-Z. Returns (rows, total)."""
        stmt = self.query().where(User.is_active.is_(True))
        if q and q.strip():
            stmt = stmt.where(User.full_name.icontains(q.strip(), autoescape=True))
        if department_id:
            stmt = stmt.where(User.department_id == department_id)
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        rows = self.db.execute(
            stmt.with_only_columns(User.id, User.full_name, User.role, User.department_id, Department.name)
            .outerjoin(Department, Department.id == User.department_id)
            .order_by(User.full_name, User.id)
            .offset((page - 1) * size)
            .limit(size)
        ).all()
        return rows, total


class UserAccountRepository:
    """Look-ups across ALL organizations. Only for login, signup and token checks,
    where we don't know the organization yet. Don't use it for anything else."""

    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, user_id: uuid.UUID) -> User | None:
        return self.db.scalars(select(User).where(User.id == user_id, User.deleted_at.is_(None))).first()

    def get_by_email(self, email: str) -> User | None:
        return self.db.scalars(select(User).where(User.email == email.lower(), User.deleted_at.is_(None))).first()

    def email_taken(self, email: str) -> bool:
        # Includes soft-deleted users: the email column is unique in the database.
        return self.db.scalar(select(func.count()).where(User.email == email.lower())) > 0
