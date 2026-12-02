"""Refresh tokens: let a logged-in user get new 15-minute access tokens for up to 7 days.

Rotation: every time a refresh token is used, it is revoked and a new one is issued
(`replaced_by_id` points to the new one). All tokens from one login share a `family_id`.
If a token that was already rotated is used again, someone has a stolen copy, so the
whole family is revoked and everyone using it has to log in again.
"""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, Timestamps, UUIDPrimaryKey


class RefreshToken(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "refresh_tokens"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)  # sha256 of the token, never the token
    family_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    replaced_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
