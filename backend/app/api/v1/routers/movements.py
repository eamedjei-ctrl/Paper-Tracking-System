"""/api/v1/movements : transfers waiting for you, transfers you sent, and responding to them.

Typical flow: A calls POST /documents/{id}/transfer -> B sees it in GET /movements/pending ->
B calls POST /movements/{id}/acknowledge -> B is now the holder.
"""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user
from app.core.tenancy import Tenant, get_tenant
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import Page, PageParams
from app.schemas.movement import MovementOut, RejectRequest
from app.services.movement import MovementService

router = APIRouter(prefix="/movements", tags=["movements"])


@router.get("/pending", response_model=Page[MovementOut])
def pending_for_me(
    params: PageParams = Depends(),
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """Documents sent TO YOU that you haven't acknowledged or rejected yet (newest first)."""
    items, total = MovementService(db, tenant).pending_for_me(me, params.page, params.size)
    return Page(items=items, total=total, page=params.page, size=params.size)


@router.get("/sent", response_model=Page[MovementOut])
def sent_by_me(
    params: PageParams = Depends(),
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """Transfers YOU sent that are still waiting for the recipient."""
    items, total = MovementService(db, tenant).sent_by_me(me, params.page, params.size)
    return Page(items=items, total=total, page=params.page, size=params.size)


@router.get("/{movement_id}", response_model=MovementOut)
def get_movement(
    movement_id: uuid.UUID,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    return MovementService(db, tenant).get(me, movement_id)


@router.post("/{movement_id}/acknowledge", response_model=MovementOut)
def acknowledge(
    movement_id: uuid.UUID,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """Confirm you physically received the document. Only the recipient. You become the holder."""
    service = MovementService(db, tenant)
    return service.to_out([service.acknowledge(me, movement_id)])[0]


@router.post("/{movement_id}/reject", response_model=MovementOut)
def reject(
    movement_id: uuid.UUID,
    data: RejectRequest,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """Refuse a document sent to you (a reason is required). The sender keeps holding it."""
    service = MovementService(db, tenant)
    return service.to_out([service.reject(me, movement_id, data)])[0]


@router.post("/{movement_id}/cancel", response_model=MovementOut)
def cancel(
    movement_id: uuid.UUID,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """Call back a transfer before it is acknowledged. Only the sender or an admin."""
    service = MovementService(db, tenant)
    return service.to_out([service.cancel(me, movement_id)])[0]
