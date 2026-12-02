"""Base class for repositories of organization-owned tables.

A repository is the ONLY place that talks to the database for a table. Services call it;
endpoints never write queries themselves.

TenantRepository is built with a Tenant (see app/core/tenancy.py) and automatically:
  - filters every query by organization_id = tenant
  - hides soft-deleted rows (deleted_at is set)
  - stamps organization_id on new rows
So forgetting the filter is impossible.
"""

import uuid
from typing import TYPE_CHECKING, Any, ClassVar

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFound
from app.db.base import Base

if TYPE_CHECKING:  # only for type hints (a normal import would be circular)
    from app.core.tenancy import Tenant


class TenantRepository[M: Base]:  # M = the model class, e.g. User
    model: ClassVar[type]  # set by each subclass, e.g. `model = User`
    not_found_message: ClassVar[str] = "Not found"

    def __init__(self, db: Session, tenant: "Tenant"):
        self.db = db
        self.tenant = tenant

    def query(self) -> Select:
        """SELECT ... WHERE organization_id = <tenant> [AND deleted_at IS NULL]. Build every query on this."""
        stmt = select(self.model).where(self.model.organization_id == self.tenant.organization_id)
        if hasattr(self.model, "deleted_at"):
            stmt = stmt.where(self.model.deleted_at.is_(None))
        return stmt

    def get(self, id: uuid.UUID) -> M | None:
        return self.db.scalars(self.query().where(self.model.id == id)).first()

    def get_or_404(self, id: uuid.UUID) -> M:
        obj = self.get(id)
        if obj is None:  # also the answer for "exists, but in another organization"
            raise NotFound(self.not_found_message)
        return obj

    def list_page(self, *, page: int, size: int, filters: tuple[Any, ...] = (), order_by: Any = None):
        """Return (items, total) for one page."""
        stmt = self.query().where(*filters)
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        stmt = stmt.order_by(order_by if order_by is not None else self.model.created_at.desc())
        items = list(self.db.scalars(stmt.offset((page - 1) * size).limit(size)))
        return items, total

    def add(self, obj: M) -> M:
        obj.organization_id = self.tenant.organization_id  # always the caller's organization
        self.db.add(obj)
        self.db.flush()  # sends the INSERT now so obj.id etc. are filled in
        return obj
