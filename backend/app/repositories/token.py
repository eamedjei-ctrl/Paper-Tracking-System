"""Database access for refresh tokens and password-reset tokens (looked up by their hash)."""

import uuid

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.password_reset_token import PasswordResetToken
from app.models.refresh_token import RefreshToken


class RefreshTokenRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        return self.db.scalars(select(RefreshToken).where(RefreshToken.token_hash == token_hash)).first()

    def add(self, token: RefreshToken) -> RefreshToken:
        self.db.add(token)
        self.db.flush()
        return token

    def revoke_family(self, family_id: uuid.UUID) -> None:
        self.db.execute(update(RefreshToken).where(RefreshToken.family_id == family_id).values(revoked=True))

    def revoke_all_for_user(self, user_id: uuid.UUID) -> None:
        self.db.execute(update(RefreshToken).where(RefreshToken.user_id == user_id).values(revoked=True))


class PasswordResetRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_hash(self, token_hash: str) -> PasswordResetToken | None:
        return self.db.scalars(select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)).first()

    def add(self, token: PasswordResetToken) -> PasswordResetToken:
        self.db.add(token)
        self.db.flush()
        return token
