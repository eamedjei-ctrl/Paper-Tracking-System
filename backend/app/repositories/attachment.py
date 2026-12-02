"""Database access for attachments."""

import uuid

from app.models.attachment import Attachment
from app.repositories.base import TenantRepository


class AttachmentRepository(TenantRepository[Attachment]):
    model = Attachment
    not_found_message = "Attachment not found"

    def for_document(self, document_id: uuid.UUID) -> list[Attachment]:
        stmt = self.query().where(Attachment.document_id == document_id).order_by(Attachment.created_at)
        return list(self.db.scalars(stmt))
