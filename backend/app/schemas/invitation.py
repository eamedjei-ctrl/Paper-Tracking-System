"""Request/response shapes for invitations."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import UserRole
from app.schemas.common import Email, Password


class InvitationCreate(BaseModel):
    email: Email
    role: UserRole = UserRole.STAFF
    department_id: uuid.UUID | None = None


class InvitationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    role: UserRole
    department_id: uuid.UUID | None
    status: str  # pending | accepted | revoked | expired
    expires_at: datetime
    accepted_at: datetime | None
    revoked_at: datetime | None
    invited_by: uuid.UUID | None
    created_at: datetime


class InvitationCreated(InvitationOut):
    # Only filled outside production, until email sending exists (Phase 6).
    invite_url: str | None = None


class InvitationAccept(BaseModel):
    token: str = Field(max_length=200)
    full_name: str = Field(min_length=2, max_length=200)
    password: Password
    phone: str | None = Field(None, max_length=30)
