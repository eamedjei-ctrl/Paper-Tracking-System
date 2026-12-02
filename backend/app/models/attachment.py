"""A file attached to a document (scan, photo, Word file). The file itself lives in storage
(see app/integrations/storage.py); this row only describes it."""

import uuid

from sqlalchemy import BigInteger, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, SoftDelete, Timestamps, UUIDPrimaryKey


class Attachment(UUIDPrimaryKey, Timestamps, SoftDelete, Base):
    __tablename__ = "attachments"

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"))
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id"))
    file_key: Mapped[str] = mapped_column(String(400), unique=True)  # address in storage
    file_name: Mapped[str] = mapped_column(String(200))  # cleaned-up original name, shown to users
    mime_type: Mapped[str] = mapped_column(String(100))  # detected from the content, not the name
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    uploaded_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))

    __table_args__ = (Index("ix_attachments_org_document", "organization_id", "document_id"),)
