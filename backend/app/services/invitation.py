"""Business rules for inviting people into an organization."""

import logging
import uuid
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError, Conflict, Forbidden, NotFound
from app.core.security import hash_password, hash_token, new_opaque_token
from app.core.tenancy import Tenant
from app.db.base import utcnow
from app.db.timeutil import as_utc
from app.models.enums import UserRole
from app.models.invitation import Invitation
from app.models.user import User
from app.repositories.department import DepartmentRepository
from app.repositories.invitation import InvitationRepository, get_invitation_by_token_hash
from app.repositories.user import UserAccountRepository
from app.schemas.auth import TokenResponse
from app.schemas.invitation import InvitationAccept, InvitationCreate, InvitationCreated, InvitationOut
from app.services.audit import log_action
from app.services.auth import issue_tokens
from app.workers.queue import enqueue

log = logging.getLogger("app.invitations")


class InvitationService:
    def __init__(self, db: Session, tenant: Tenant):
        self.db = db
        self.invitations = InvitationRepository(db, tenant)

    def create(self, actor: User, data: InvitationCreate) -> InvitationCreated:
        if data.role == UserRole.OWNER and actor.role != UserRole.OWNER:
            raise Forbidden("Only an owner can invite another owner")
        if UserAccountRepository(self.db).email_taken(data.email):
            raise Conflict("Someone with this email already has an account", code="email_taken")
        if data.department_id is not None:  # must be a department of this organization
            DepartmentRepository(self.db, self.invitations.tenant).get_or_404(data.department_id)
        # Inviting the same person again replaces the older invitation.
        for old in self.invitations.pending_for_email(data.email):
            old.revoked_at = utcnow()

        raw = new_opaque_token()
        inv = self.invitations.add(
            Invitation(
                email=data.email,
                role=data.role,
                department_id=data.department_id,
                token_hash=hash_token(raw),
                expires_at=utcnow() + timedelta(days=get_settings().invitation_days),
                invited_by=actor.id,
            )
        )
        _audit(self.db, inv, actor.id, "invitation.created")
        self.db.commit()

        settings = get_settings()
        link = f"{settings.frontend_url}/accept-invite?token={raw}"
        org = actor.organization
        enqueue(
            "send_email",
            template="invitation",
            context={
                "to": inv.email,
                "inviter_name": actor.full_name,
                "org_name": org.name,
                "org_logo_url": org.logo_url,
                "role": UserRole(inv.role).value,
                "link_url": link,
                "days": settings.invitation_days,
            },
        )
        out = InvitationCreated.model_validate(inv)
        if settings.environment != "production":
            out.invite_url = link  # handy while developing; production only emails it
        return out

    def list(self, page: int, size: int) -> tuple[list[InvitationOut], int]:
        items, total = self.invitations.list_page(page=page, size=size)
        return [InvitationOut.model_validate(i) for i in items], total

    def revoke(self, actor: User, invitation_id: uuid.UUID) -> None:
        inv = self.invitations.get_or_404(invitation_id)
        if inv.accepted_at is not None:
            raise Conflict("This invitation was already accepted", code="invitation_accepted")
        if inv.revoked_at is None:
            inv.revoked_at = utcnow()
            _audit(self.db, inv, actor.id, "invitation.revoked")
            self.db.commit()


def accept_invitation(db: Session, data: InvitationAccept) -> TokenResponse:
    """Turn an invitation into a user account. No login needed: the secret token is the proof."""
    inv = get_invitation_by_token_hash(db, hash_token(data.token))
    if inv is None:
        raise NotFound("Invitation not found", code="invitation_not_found")
    if inv.accepted_at is not None:
        raise AppError("This invitation has already been used", code="invitation_used")
    if inv.revoked_at is not None:
        raise AppError("This invitation has been cancelled", code="invitation_revoked")
    if as_utc(inv.expires_at) < utcnow():
        raise AppError("This invitation has expired. Ask for a new one.", code="invitation_expired")
    if UserAccountRepository(db).email_taken(inv.email):
        raise Conflict("Someone with this email already has an account", code="email_taken")

    user = User(
        organization_id=inv.organization_id,  # the organization comes from the invitation, nowhere else
        full_name=data.full_name,
        email=inv.email,
        phone=data.phone,
        hashed_password=hash_password(data.password),
        role=inv.role,
        department_id=inv.department_id,
        last_login_at=utcnow(),
    )
    db.add(user)
    db.flush()
    inv.accepted_at = utcnow()
    tokens, _ = issue_tokens(db, user)
    _audit(db, inv, user.id, "invitation.accepted")
    db.commit()
    return tokens


def _audit(db: Session, inv: Invitation, user_id: uuid.UUID, action: str) -> None:
    log_action(
        db,
        organization_id=inv.organization_id,
        user_id=user_id,
        action=action,
        entity_type="invitation",
        entity_id=inv.id,
        details={"email": inv.email, "role": UserRole(inv.role).value},
    )
