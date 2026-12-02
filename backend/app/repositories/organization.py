"""Database access for organizations."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.organization import Organization


class OrganizationRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, org_id: uuid.UUID) -> Organization | None:
        return self.db.get(Organization, org_id)

    def slug_exists(self, slug: str) -> bool:
        return self.db.scalars(select(Organization.id).where(Organization.slug == slug)).first() is not None

    def prefix_exists(self, prefix: str) -> bool:
        stmt = select(Organization.id).where(Organization.tracking_prefix == prefix)
        return self.db.scalars(stmt).first() is not None

    def add(self, org: Organization) -> Organization:
        self.db.add(org)
        self.db.flush()
        return org
