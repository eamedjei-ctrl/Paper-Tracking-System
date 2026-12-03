"""/api/v1/users : manage the people in your organization (admins and owners)."""

import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.exceptions import Forbidden
from app.core.permissions import get_current_user, has_role, require_role
from app.core.tenancy import Tenant, get_tenant
from app.db.session import get_db
from app.models.user import User
from app.repositories.user import UserRepository
from app.schemas.common import Page, PageParams
from app.schemas.preferences import PreferencesOut, PreferencesUpdate
from app.schemas.user import DirectoryEntry, UserOut, UserUpdate
from app.services.preferences import get_preferences, update_preferences
from app.services.user import UserService

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=Page[UserOut], dependencies=[Depends(require_role("admin"))])
def list_users(params: PageParams = Depends(), db: Session = Depends(get_db), tenant: Tenant = Depends(get_tenant)):
    items, total = UserService(db, tenant).list(params.page, params.size)
    return Page(items=items, total=total, page=params.page, size=params.size)


@router.get("/me/notification-preferences", response_model=PreferencesOut)
def my_notification_preferences(me: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """For every event: in-app / email / SMS on or off, plus your SMS phone number."""
    return get_preferences(db, me)


@router.patch("/me/notification-preferences", response_model=PreferencesOut)
def change_my_notification_preferences(
    data: PreferencesUpdate, me: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Example: {"phone": "0241234567", "preferences": [{"event": "overdue", "sms": true}]}"""
    return update_preferences(db, me, data)


@router.get("/directory", response_model=Page[DirectoryEntry], dependencies=[Depends(get_current_user)])
def user_directory(
    q: str | None = Query(None, description="Search by name"),
    department_id: uuid.UUID | None = None,
    params: PageParams = Depends(),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """Everyone in your organization can use this (e.g. to choose who to transfer a document to).
    Only ACTIVE users, and only name, role and department: no email or phone."""
    rows, total = UserRepository(db, tenant).directory(
        page=params.page, size=params.size, q=q, department_id=department_id
    )
    items = [DirectoryEntry(id=r[0], full_name=r[1], role=r[2], department_id=r[3], department_name=r[4]) for r in rows]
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
