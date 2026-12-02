"""Response shapes for attachments."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AttachmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    document_id: uuid.UUID
    file_name: str
    mime_type: str
    size_bytes: int
    uploaded_by: uuid.UUID
    created_at: datetime


class DownloadLink(BaseModel):
    url: str  # open this to download; it stops working after expires_in seconds
    expires_in: int
