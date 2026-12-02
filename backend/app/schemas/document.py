"""Request/response shapes for documents.

Status values are lowercase: received, in_review, approved, rejected, archived.
Priority values: low, normal, high, urgent.
"""

import uuid
from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import DocumentPriority, DocumentStatus
from app.schemas.movement import MovementOut


class DocumentCreate(BaseModel):
    title: str = Field(min_length=2, max_length=300, examples=["Request for transcript"])
    description: str | None = Field(None, max_length=5000)
    document_type: str | None = Field(None, max_length=80, examples=["letter"])
    priority: DocumentPriority = DocumentPriority.NORMAL
    is_confidential: bool = False
    due_date: date | None = Field(None, examples=["2026-12-31"])
    # Leave empty to use your own department.
    department_id: uuid.UUID | None = None


class DocumentUpdate(BaseModel):
    """PATCH /documents/{id}: send only what changes."""

    title: str | None = Field(None, min_length=2, max_length=300)
    description: str | None = Field(None, max_length=5000)
    document_type: str | None = Field(None, max_length=80)
    priority: DocumentPriority | None = None
    due_date: date | None = None


class StatusChange(BaseModel):
    status: DocumentStatus
    remarks: str | None = Field(None, max_length=2000, examples=["Checked and forwarded for approval"])


class DocumentSort(StrEnum):
    """?sort=... A leading "-" means reverse (biggest/newest first)."""

    CREATED_AT = "created_at"
    CREATED_AT_DESC = "-created_at"
    DUE_DATE = "due_date"
    DUE_DATE_DESC = "-due_date"
    PRIORITY = "priority"  # low first
    PRIORITY_DESC = "-priority"  # urgent first


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    tracking_number: str
    title: str
    description: str | None
    document_type: str | None
    priority: DocumentPriority
    status: DocumentStatus
    is_confidential: bool
    created_by: uuid.UUID
    current_holder_id: uuid.UUID | None
    current_department_id: uuid.UUID | None
    due_date: date | None
    is_overdue: bool  # worked out on the fly: due date passed and not approved/rejected/archived
    last_moved_at: datetime | None  # when it last changed hands (acknowledged transfer)
    pending_movement_id: uuid.UUID | None  # a transfer waiting to be acknowledged, if any
    created_at: datetime
    updated_at: datetime


class DocumentDetailOut(DocumentOut):
    """GET /documents/{id}: the document plus its full movement history (oldest first)."""

    movements: list[MovementOut]
