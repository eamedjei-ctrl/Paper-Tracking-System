"""Attachments: upload, list, download (signed expiring link) and delete.

Rules:
- Only PDF, JPG, PNG and DOCX, recognised by their CONTENT (app/core/filetypes.py), not the name.
- At most MAX_UPLOAD_MB (default 10 MB).
- Upload: the current holder, the creator, or an admin. Not on archived documents.
- See/download: anyone who may see the document (confidential + tenant rules -> 404 otherwise).
- Delete: whoever uploaded it, or an admin. Soft delete (the row stays; the file is removed
  from storage so it no longer counts towards the organization's storage use).
- The organization's storage_bytes_used goes up/down with every upload/delete (Phase 7 limits).
"""

import uuid

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError, Conflict, Forbidden, NotFound
from app.core.filetypes import detect_file_type
from app.core.permissions import has_role
from app.core.tenancy import Tenant
from app.db.base import utcnow
from app.integrations.storage import Storage, build_key, get_storage, safe_filename
from app.models.attachment import Attachment
from app.models.enums import DocumentStatus, UserRole
from app.models.organization import Organization
from app.models.user import User
from app.repositories.attachment import AttachmentRepository
from app.repositories.document import DocumentRepository
from app.schemas.attachment import DownloadLink
from app.services import usage
from app.services.audit import log_action


class FileTooLarge(AppError):
    status_code, code = 413, "file_too_large"


class AttachmentService:
    def __init__(self, db: Session, tenant: Tenant, storage: Storage | None = None):
        self.db = db
        self.tenant = tenant
        self.storage = storage or get_storage()
        self.attachments = AttachmentRepository(db, tenant)
        self.documents = DocumentRepository(db, tenant)

    def _audit(self, actor: User, action: str, att: Attachment, details: dict | None = None) -> None:
        log_action(
            self.db,
            organization_id=self.tenant.organization_id,
            user_id=actor.id,
            action=action,
            entity_type="document",  # so it shows in the document's audit trail
            entity_id=att.document_id,
            details={"attachment_id": str(att.id), "file_name": att.file_name, **(details or {})},
        )

    def _change_storage_used(self, delta: int) -> None:
        # One UPDATE ... SET x = x + delta, so two uploads at once can't overwrite each other's count.
        self.db.execute(
            update(Organization)
            .where(Organization.id == self.tenant.organization_id)
            .values(storage_bytes_used=Organization.storage_bytes_used + delta)
        )
        total = self.db.scalar(
            select(Organization.storage_bytes_used).where(Organization.id == self.tenant.organization_id)
        )
        usage.set_storage(self.db, self.tenant.organization_id, total or 0)  # this month's usage row

    def _visible(self, actor: User, att: Attachment) -> None:
        """404 unless the user may see the attachment's document."""
        try:
            self.documents.get_visible_or_404(actor, att.document_id)
        except NotFound:
            raise NotFound(self.attachments.not_found_message) from None

    # ---------- upload ----------
    def upload(self, actor: User, document_id: uuid.UUID, filename: str, content: bytes) -> Attachment:
        doc = self.documents.get_visible_or_404(actor, document_id)
        if not (has_role(actor, UserRole.ADMIN) or actor.id in (doc.current_holder_id, doc.created_by)):
            raise Forbidden("Only the current holder, the creator or an admin can add files")
        if doc.status == DocumentStatus.ARCHIVED:
            raise Conflict("Archived documents can't get new files", code="document_archived")
        max_bytes = get_settings().max_upload_mb * 1024 * 1024
        if len(content) > max_bytes:
            raise FileTooLarge(f"Files can be at most {get_settings().max_upload_mb} MB")
        if not content:
            raise AppError("The file is empty", code="empty_file")
        kind = detect_file_type(content)
        if kind is None:
            raise AppError(
                "Only PDF, JPG, PNG and Word (.docx) files are allowed. "
                "(We check the file's contents, so renaming a file doesn't help.)",
                code="file_type_not_allowed",
            )
        # Clean name, with the extension that matches the REAL type.
        stem = safe_filename(filename).rsplit(".", 1)[0][:90] or "file"
        name = f"{stem}{kind.extension}"
        key = build_key(self.tenant.organization_id, doc.id, name)

        # 1) save the file, 2) save the row + storage count + audit in one transaction.
        # If step 2 fails, remove the file again so no orphan file is left behind.
        self.storage.upload(content, key, kind.mime_type)
        try:
            att = self.attachments.add(
                Attachment(
                    document_id=doc.id,
                    file_key=key,
                    file_name=name,
                    mime_type=kind.mime_type,
                    size_bytes=len(content),
                    uploaded_by=actor.id,
                )
            )
            self._change_storage_used(len(content))
            self._audit(actor, "attachment.uploaded", att, {"size_bytes": len(content), "mime_type": kind.mime_type})
            self.db.commit()
        except Exception:
            self.db.rollback()
            self.storage.delete(key)
            raise
        return att

    # ---------- read ----------
    def list(self, actor: User, document_id: uuid.UUID) -> list[Attachment]:
        doc = self.documents.get_visible_or_404(actor, document_id)
        return self.attachments.for_document(doc.id)

    def download_link(self, actor: User, attachment_id: uuid.UUID, base_url: str) -> DownloadLink:
        att = self.attachments.get_or_404(attachment_id)
        self._visible(actor, att)
        seconds = get_settings().download_url_seconds
        url = self.storage.get_download_url(
            att.file_key, filename=att.file_name, mime_type=att.mime_type, expires_seconds=seconds, base_url=base_url
        )
        self._audit(actor, "attachment.downloaded", att)
        self.db.commit()
        return DownloadLink(url=url, expires_in=seconds)

    # ---------- delete ----------
    def delete(self, actor: User, attachment_id: uuid.UUID) -> None:
        att = self.attachments.get_or_404(attachment_id)
        self._visible(actor, att)
        if not (has_role(actor, UserRole.ADMIN) or actor.id == att.uploaded_by):
            raise Forbidden("Only the person who uploaded this file or an admin can delete it")
        att.deleted_at = utcnow()
        self._change_storage_used(-att.size_bytes)
        self._audit(actor, "attachment.deleted", att)
        self.db.commit()
        self.storage.delete(att.file_key)  # after the commit: the row is the source of truth
