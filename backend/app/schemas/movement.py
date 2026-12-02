"""Request/response shapes for transfers (movements).

Time fields in responses (each given in seconds AND as easy text like "2h 5m"):
- time_to_acknowledge: from "sent" (moved_at) to "confirmed received" (acknowledged_at).
  Empty unless the movement was acknowledged.
- time_held: how long the RECIPIENT held the document after confirming it: from their
  acknowledged_at until the next acknowledged hand-over of that document; if they still hold
  it, until now (and is_current_holding = true). Empty unless the movement was acknowledged.
"""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field

from app.models.enums import MovementStatus


class TransferRequest(BaseModel):
    to_user_id: uuid.UUID
    remarks: str | None = Field(None, max_length=2000, examples=["Please sign and return"])
    # Optional new due date. Applied to the document when the recipient ACKNOWLEDGES.
    due_date: date | None = None


class RejectRequest(BaseModel):
    reason: str = Field(min_length=2, max_length=2000, examples=["This isn't for my office"])


class MovementOut(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID
    document_tracking_number: str
    document_title: str
    status: MovementStatus
    from_user_id: uuid.UUID | None
    from_user_name: str | None
    to_user_id: uuid.UUID
    to_user_name: str | None
    from_department_id: uuid.UUID | None
    from_department_name: str | None
    to_department_id: uuid.UUID | None
    to_department_name: str | None
    moved_by: uuid.UUID
    moved_by_name: str | None
    moved_at: datetime
    remarks: str | None
    new_due_date: date | None
    acknowledged_at: datetime | None
    acknowledged_by: uuid.UUID | None
    acknowledged_by_name: str | None
    rejection_reason: str | None
    closed_at: datetime | None  # when it was rejected or cancelled
    time_to_acknowledge_seconds: int | None
    time_to_acknowledge: str | None  # e.g. "3h 12m"
    time_held_seconds: int | None
    time_held: str | None
    is_current_holding: bool  # true = this recipient still holds the document
