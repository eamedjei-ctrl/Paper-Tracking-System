"""Business rules for the organization settings."""

from sqlalchemy.orm import Session

from app.core.exceptions import NotFound
from app.core.tenancy import Tenant
from app.models.organization import Organization
from app.repositories.organization import OrganizationRepository
from app.schemas.organization import OrganizationUpdate


class OrganizationService:
    def __init__(self, db: Session, tenant: Tenant):
        self.db = db
        self.tenant = tenant

    def get(self) -> Organization:
        # Always the caller's own organization: the id comes from the tenant, never the request.
        org = OrganizationRepository(self.db).get(self.tenant.organization_id)
        if org is None:
            raise NotFound("Organization not found")
        return org

    def update(self, data: OrganizationUpdate) -> Organization:
        org = self.get()
        for field, value in data.model_dump(exclude_unset=True).items():
            if field in ("public_tracking_enabled", "sms_enabled") and value is None:
                continue  # on/off only; "null" means "no change"
            setattr(org, field, value)
        self.db.commit()
        return org
