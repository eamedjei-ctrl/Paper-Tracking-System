"""Request/response shapes for departments."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DepartmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150, examples=["Registry"])
    code: str | None = Field(None, max_length=20, examples=["REG"])
    location: str | None = Field(None, max_length=200, examples=["Main block, room 4"])
    head_user_id: uuid.UUID | None = None


class DepartmentUpdate(BaseModel):
    """PATCH: send only what changes. Send "head_user_id": null to remove the head."""

    name: str | None = Field(None, min_length=2, max_length=150)
    code: str | None = Field(None, max_length=20)
    location: str | None = Field(None, max_length=200)
    head_user_id: uuid.UUID | None = None


class DepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    code: str | None
    location: str | None
    head_user_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
