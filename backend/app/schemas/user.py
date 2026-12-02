"""Request/response shapes for users. Note: no password hash ever appears in a response."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import UserRole
from app.schemas.organization import OrganizationOut


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    full_name: str
    email: str
    phone: str | None
    role: UserRole
    department_id: uuid.UUID | None
    is_active: bool
    is_superadmin: bool
    last_login_at: datetime | None
    created_at: datetime


class MeOut(UserOut):
    """GET /auth/me: you, plus your organization."""

    organization: OrganizationOut


class UserUpdate(BaseModel):
    """PATCH /users/{id}: send only what changes."""

    full_name: str | None = Field(None, min_length=2, max_length=200)
    phone: str | None = Field(None, max_length=30)
    role: UserRole | None = None
    department_id: uuid.UUID | None = None
    is_active: bool | None = None


class DirectoryEntry(BaseModel):
    """GET /users/directory: just enough to pick a person (e.g. a transfer recipient).
    Deliberately NO email, phone or other personal details."""

    id: uuid.UUID
    full_name: str
    role: UserRole
    department_id: uuid.UUID | None
    department_name: str | None
