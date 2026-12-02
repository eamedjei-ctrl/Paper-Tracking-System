"""Attachments: files on a document.

POST   /documents/{id}/attachments   upload (multipart form, field name "file")
GET    /documents/{id}/attachments   list
GET    /attachments/{id}/download    get a download link that works for 5 minutes
DELETE /attachments/{id}             delete (uploader or admin)
GET    /files/{token}                the download itself (local storage only; no login, the
                                     signed token in the link is the permission)
"""

import uuid

from fastapi import APIRouter, Depends, File, Request, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import NotFound
from app.core.permissions import get_current_user
from app.core.tenancy import Tenant, get_tenant
from app.db.session import get_db
from app.integrations.storage import LocalStorage, get_storage, read_download_token
from app.models.user import User
from app.schemas.attachment import AttachmentOut, DownloadLink
from app.services.attachment import AttachmentService, FileTooLarge

router = APIRouter(tags=["attachments"])


@router.post("/documents/{document_id}/attachments", response_model=AttachmentOut, status_code=201)
def upload_attachment(
    document_id: uuid.UUID,
    file: UploadFile = File(..., description="PDF, JPG, PNG or DOCX, max 10 MB"),
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    limit = get_settings().max_upload_mb * 1024 * 1024
    content = file.file.read(limit + 1)  # read at most 1 byte more than allowed
    if len(content) > limit:
        raise FileTooLarge(f"Files can be at most {get_settings().max_upload_mb} MB")
    return AttachmentService(db, tenant).upload(me, document_id, file.filename or "file", content)


@router.get("/documents/{document_id}/attachments", response_model=list[AttachmentOut])
def list_attachments(
    document_id: uuid.UUID,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    return AttachmentService(db, tenant).list(me, document_id)


@router.get("/attachments/{attachment_id}/download", response_model=DownloadLink)
def download_attachment(
    attachment_id: uuid.UUID,
    request: Request,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """Returns {"url", "expires_in"}. Open the url to download (it expires after 5 minutes)."""
    return AttachmentService(db, tenant).download_link(me, attachment_id, base_url=str(request.base_url))


@router.delete("/attachments/{attachment_id}", status_code=204)
def delete_attachment(
    attachment_id: uuid.UUID,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    AttachmentService(db, tenant).delete(me, attachment_id)
    return Response(status_code=204)


@router.get("/files/{token}", include_in_schema=False)
def serve_local_file(token: str):
    storage = get_storage()
    claims = read_download_token(token)
    if claims is None or not isinstance(storage, LocalStorage):
        raise NotFound("This download link is invalid or has expired", code="link_expired")
    try:
        path = storage._path(claims["key"])
    except ValueError:
        raise NotFound("This download link is invalid or has expired", code="link_expired") from None
    if not path.exists():
        raise NotFound("File not found")
    return FileResponse(path, media_type=claims["mime"], filename=claims["name"])
