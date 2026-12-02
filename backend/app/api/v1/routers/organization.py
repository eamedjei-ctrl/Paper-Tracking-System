"""/api/v1/organization : your own organization's settings."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user, require_role
from app.core.tenancy import Tenant, get_tenant
from app.db.session import get_db
from app.schemas.organization import OrganizationOut, OrganizationUpdate
from app.services.organization import OrganizationService

router = APIRouter(prefix="/organization", tags=["organization"])


@router.get("", response_model=OrganizationOut, dependencies=[Depends(get_current_user)])
def get_organization(db: Session = Depends(get_db), tenant: Tenant = Depends(get_tenant)):
    return OrganizationService(db, tenant).get()


@router.patch("", response_model=OrganizationOut, dependencies=[Depends(require_role("admin"))])
def update_organization(data: OrganizationUpdate, db: Session = Depends(get_db), tenant: Tenant = Depends(get_tenant)):
    return OrganizationService(db, tenant).update(data)
