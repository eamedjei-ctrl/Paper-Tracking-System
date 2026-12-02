"""/api/v1/users : manage the people in your organization (admins and owners)."""

import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.exceptions import Forbidden
from app.core.permissions import get_current_user, has_role, require_role
from app.core.tenancy import Tenant, get_tenant
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import Page, PageParams
from app.schemas.user import UserOut, UserUpdate
from app.services.user import UserService

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=Page[UserOut], dependencies=[Depends(require_role("admin"))])
def list_users(params: PageParams = Depends(), db: Session = Depends(get_db), tenant: Tenant = Depends(get_tenant)):
    items, total = UserService(db, tenant).list(params.page, params.size)
    return Page(items=items, total=total, page=params.page, size=params.size)


@router.get("/{user_id}", response_model=UserOut)
def get_user(
    user_id: uuid.UUID,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """Admins can see anyone in the organization; everyone else only themselves."""
    if user_id != me.id and not has_role(me, "admin"):
        raise Forbidden("You can only view your own profile")
    return UserService(db, tenant).get(user_id)


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: uuid.UUID,
    data: UserUpdate,
    me: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    return UserService(db, tenant).update(me, user_id, data)


@router.delete("/{user_id}", status_code=204)
def delete_user(
    user_id: uuid.UUID,
    me: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """Deactivate and hide a user (soft delete). You can't delete yourself."""
    UserService(db, tenant).delete(me, user_id)
    return Response(status_code=204)
