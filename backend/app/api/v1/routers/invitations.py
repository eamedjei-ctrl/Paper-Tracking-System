"""/api/v1/invitations : invite people to join your organization."""

import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.auth_cookies import set_auth_cookies
from app.core.permissions import require_role
from app.core.tenancy import Tenant, get_tenant
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import TokenResponse
from app.schemas.common import Page, PageParams
from app.schemas.invitation import InvitationAccept, InvitationCreate, InvitationCreated, InvitationOut
from app.services.invitation import InvitationService, accept_invitation

router = APIRouter(prefix="/invitations", tags=["invitations"])


@router.post("", response_model=InvitationCreated, status_code=201)
def create_invitation(
    data: InvitationCreate,
    me: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    """Invite someone. Outside production the response includes `invite_url` (no emails yet)."""
    return InvitationService(db, tenant).create(me, data)


@router.get("", response_model=Page[InvitationOut], dependencies=[Depends(require_role("admin"))])
def list_invitations(
    params: PageParams = Depends(), db: Session = Depends(get_db), tenant: Tenant = Depends(get_tenant)
):
    items, total = InvitationService(db, tenant).list(params.page, params.size)
    return Page(items=items, total=total, page=params.page, size=params.size)


@router.post("/accept", response_model=TokenResponse, status_code=201)
def accept(data: InvitationAccept, response: Response, db: Session = Depends(get_db)):
    """Public: the invited person sets their name and password and is logged in."""
    tokens = accept_invitation(db, data)
    set_auth_cookies(response, tokens.refresh_token)  # logged in straight away (website cookie)
    return tokens


@router.delete("/{invitation_id}", status_code=204)
def revoke_invitation(
    invitation_id: uuid.UUID,
    me: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
    tenant: Tenant = Depends(get_tenant),
):
    InvitationService(db, tenant).revoke(me, invitation_id)
    return Response(status_code=204)
