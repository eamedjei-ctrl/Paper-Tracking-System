"""QR codes and printable labels for documents.

  GET  /documents/{id}/qr              PNG QR code   (?label=true -> a sticker image with text)
  GET  /documents/{id}/qr/label.pdf    one printable label (PDF)
  POST /documents/qr/batch             {"document_ids": [...]} -> one A4 PDF sheet of labels
Same visibility rules as the documents themselves (404 if you may not see one).
"""

import uuid

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user
from app.core.tenancy import Tenant, get_tenant
from app.db.session import get_db
from app.models.organization import Organization
from app.models.user import User
from app.services import qr
from app.services.document import DocumentService

router = APIRouter(prefix="/documents", tags=["qr codes"])


class BatchLabels(BaseModel):
    document_ids: list[uuid.UUID] = Field(min_length=1, max_length=120)


def _org_name(db: Session, tenant: Tenant) -> str:
    return db.get(Organization, tenant.organization_id).name


@router.post("/qr/batch", response_class=Response, responses={200: {"content": {"application/pdf": {}}}})
def batch_labels(
    data: BatchLabels,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """One PDF (A4, 12 labels per page) for several documents, in the order given."""
    service = DocumentService(db, tenant)
    ids = list(dict.fromkeys(data.document_ids))  # drop duplicates, keep order
    docs = [service.get(me, i) for i in ids]  # 404 if any one isn't visible
    pdf = qr.labels_pdf(docs, _org_name(db, tenant), sheet=True)
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": 'inline; filename="labels.pdf"'})


@router.get("/{document_id}/qr", response_class=Response, responses={200: {"content": {"image/png": {}}}})
def document_qr(
    document_id: uuid.UUID,
    label: bool = Query(False, description="true = printable sticker with tracking number, organization and title"),
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    doc = DocumentService(db, tenant).get(me, document_id)
    png = qr.label_png(doc, _org_name(db, tenant)) if label else qr.qr_png(doc.tracking_number)
    return Response(png, media_type="image/png")


@router.get(
    "/{document_id}/qr/label.pdf", response_class=Response, responses={200: {"content": {"application/pdf": {}}}}
)
def document_label_pdf(
    document_id: uuid.UUID,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    doc = DocumentService(db, tenant).get(me, document_id)
    pdf = qr.labels_pdf([doc], _org_name(db, tenant), sheet=False)
    name = f"label-{doc.tracking_number}.pdf"
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{name}"'})
