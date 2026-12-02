"""/api/v1/departments : the departments of your organization.

Everyone in the organization can list and view them; admins and owners create, edit and delete.
"""

import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user, require_role
from app.core.tenancy import Tenant, get_tenant
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import Page, PageParams
from app.schemas.department import DepartmentCreate, DepartmentOut, DepartmentUpdate
from app.services.department import DepartmentService

router = APIRouter(prefix="/departments", tags=["departments"])


@router.post("", response_model=DepartmentOut, status_code=201)
def create_department(
    data: DepartmentCreate,
    me: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """Names must be unique in your organization (ignoring upper/lower case)."""
    return DepartmentService(db, tenant).create(me, data)


@router.get("", response_model=Page[DepartmentOut], dependencies=[Depends(get_current_user)])
def list_departments(
    params: PageParams = Depends(), db: Session = Depends(get_db), tenant: Tenant = Depends(get_tenant)
):
    items, total = DepartmentService(db, tenant).list(params.page, params.size)
    return Page(items=items, total=total, page=params.page, size=params.size)


@router.get("/{department_id}", response_model=DepartmentOut, dependencies=[Depends(get_current_user)])
def get_department(department_id: uuid.UUID, db: Session = Depends(get_db), tenant: Tenant = Depends(get_tenant)):
    return DepartmentService(db, tenant).get(department_id)


@router.patch("/{department_id}", response_model=DepartmentOut)
def update_department(
    department_id: uuid.UUID,
    data: DepartmentUpdate,
    me: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    return DepartmentService(db, tenant).update(me, department_id, data)


@router.delete("/{department_id}", status_code=204)
def delete_department(
    department_id: uuid.UUID,
    me: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """Soft delete. Refused (409) while the department still holds active documents."""
    DepartmentService(db, tenant).delete(me, department_id)
    return Response(status_code=204)
