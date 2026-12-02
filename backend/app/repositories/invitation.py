"""Database access for invitations."""

from sqlalchemy import select

from app.models.invitation import Invitation
from app.repositories.base import TenantRepository


class InvitationRepository(TenantRepository[Invitation]):
    """Invitations of ONE organization."""

    model = Invitation
    not_found_message = "Invitation not found"

    def pending_for_email(self, email: str) -> list[Invitation]:
        stmt = self.query().where(
            Invitation.email == email, Invitation.accepted_at.is_(None), Invitation.revoked_at.is_(None)
        )
        return list(self.db.scalars(stmt))


def get_invitation_by_token_hash(db, token_hash: str) -> Invitation | None:
    """Used only when accepting: the person isn't logged in yet, so there is no tenant.
    The secret token itself proves which invitation (and organization) it is."""
    return db.scalars(select(Invitation).where(Invitation.token_hash == token_hash)).first()
