"""A department inside an organization, e.g. "Registry" or "Finance"."""

import uuid

from sqlalchemy import ForeignKey, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, SoftDelete, Timestamps, UUIDPrimaryKey


class Department(UUIDPrimaryKey, Timestamps, SoftDelete, Base):
    __tablename__ = "departments"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)
    name: Mapped[str] = mapped_column(String(150))
    code: Mapped[str | None] = mapped_column(String(20))  # short label, e.g. "FIN"
    location: Mapped[str | None] = mapped_column(String(200))  # e.g. "Block B, Room 12"
    # The department head (a user of the same organization). Sees confidential documents held here.
    head_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)

    __table_args__ = (
        # Safety net behind the service check: no two LIVE departments in one organization
        # may share a name, ignoring upper/lower case ("Finance" == "finance").
        # Deleted departments don't count, so a name can be reused after deleting.
        Index(
            "uq_departments_org_lower_name",
            "organization_id",
            func.lower(text("name")),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
            sqlite_where=text("deleted_at IS NULL"),
        ),
    )
