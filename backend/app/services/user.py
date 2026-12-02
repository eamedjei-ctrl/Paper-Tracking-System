"""Business rules for managing the users of an organization."""

import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import Conflict, Forbidden
from app.core.tenancy import Tenant
from app.db.base import utcnow
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.department import DepartmentRepository
from app.repositories.token import RefreshTokenRepository
from app.repositories.user import UserRepository
from app.schemas.user import UserUpdate
from app.services.audit import jsonable, log_action


class UserService:
    def __init__(self, db: Session, tenant: Tenant):
        self.db = db
        self.users = UserRepository(db, tenant)  # tenant-scoped: other orgs' users are invisible

    def list(self, page: int, size: int) -> tuple[list[User], int]:
        return self.users.list_page(page=page, size=size, order_by=User.full_name)

    def get(self, user_id: uuid.UUID) -> User:
        return self.users.get_or_404(user_id)

    def _check_owner_rules(self, actor: User, target: User, *, new_role: UserRole | None, deactivating: bool) -> None:
        # Only an owner may touch an owner, or make someone an owner.
        if (target.role == UserRole.OWNER or new_role == UserRole.OWNER) and actor.role != UserRole.OWNER:
            raise Forbidden("Only an owner can create, change or remove owners")
        # The organization must always keep at least one active owner.
        losing_owner = (
            target.role == UserRole.OWNER
            and target.is_active
            and (deactivating or (new_role is not None and new_role != UserRole.OWNER))
        )
        if losing_owner and self.users.count_active_owners() <= 1:
            raise Conflict("You can't remove the last owner. Make someone else an owner first.", code="last_owner")

    def update(self, actor: User, user_id: uuid.UUID, data: UserUpdate) -> User:
        target = self.users.get_or_404(user_id)
        changes = data.model_dump(exclude_unset=True)
        deactivating = changes.get("is_active") is False
        if "role" in changes and target.id == actor.id and changes["role"] != actor.role:
            raise Forbidden("You can't change your own role. Ask another admin or owner.")
        if deactivating and target.id == actor.id:
            raise Forbidden("You can't deactivate your own account")
        self._check_owner_rules(actor, target, new_role=changes.get("role"), deactivating=deactivating)
        if changes.get("department_id") is not None:  # must be a department of this organization
            DepartmentRepository(self.db, self.users.tenant).get_or_404(changes["department_id"])

        before = jsonable({k: getattr(target, k) for k in changes})
        old_role = target.role
        for field, value in changes.items():
            setattr(target, field, value)
        if "role" in changes and changes["role"] != old_role:
            self._audit(actor, "user.role_changed", target, {"from": old_role.value, "to": target.role.value})
        other = {k: v for k, v in changes.items() if k != "role"}
        if other:
            before_other = {k: before[k] for k in other}
            self._audit(actor, "user.updated", target, {"before": before_other, "after": jsonable(other)})
        if deactivating:
            RefreshTokenRepository(self.db).revoke_all_for_user(target.id)  # log them out everywhere
        self.db.commit()
        return target

    def delete(self, actor: User, user_id: uuid.UUID) -> None:
        """Soft delete: hide and deactivate the user. Their history stays in the database."""
        target = self.users.get_or_404(user_id)
        if target.id == actor.id:
            raise Forbidden("You can't delete your own account")
        self._check_owner_rules(actor, target, new_role=None, deactivating=True)
        target.is_active = False
        target.deleted_at = utcnow()
        RefreshTokenRepository(self.db).revoke_all_for_user(target.id)
        self._audit(actor, "user.deleted", target, {"email": target.email})
        self.db.commit()

    def _audit(self, actor: User, action: str, target: User, details: dict) -> None:
        log_action(
            self.db,
            organization_id=target.organization_id,
            user_id=actor.id,
            action=action,
            entity_type="user",
            entity_id=target.id,
            details=details,
        )
