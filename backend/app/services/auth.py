"""Business rules for signing up, logging in and staying logged in.

Services hold the rules ("what should happen"); repositories do the database work;
routers just translate HTTP to a service call. Services commit the transaction.
"""

import logging
import re
import uuid
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError, Conflict, Forbidden, Unauthorized
from app.core.security import (
    create_access_token,
    dummy_verify,
    hash_password,
    hash_token,
    new_opaque_token,
    verify_password,
)
from app.db.base import utcnow
from app.db.timeutil import as_utc
from app.models.enums import UserRole
from app.models.organization import Organization
from app.models.password_reset_token import PasswordResetToken
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.repositories.organization import OrganizationRepository
from app.repositories.token import PasswordResetRepository, RefreshTokenRepository
from app.repositories.user import UserAccountRepository
from app.schemas.auth import SignupRequest, TokenResponse
from app.services.audit import log_action
from app.workers.queue import enqueue

log = logging.getLogger("app.auth")


def issue_tokens(db: Session, user: User, family_id: uuid.UUID | None = None) -> tuple[TokenResponse, RefreshToken]:
    """Make a new access token + refresh token pair. A new login starts a new token family."""
    settings = get_settings()
    raw_refresh = new_opaque_token()
    stored = RefreshTokenRepository(db).add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(raw_refresh),  # only the hash goes in the database
            family_id=family_id or uuid.uuid4(),
            expires_at=utcnow() + timedelta(days=settings.refresh_token_days),
        )
    )
    access = create_access_token(user_id=user.id, organization_id=user.organization_id, role=user.role.value)
    tokens = TokenResponse(
        access_token=access, refresh_token=raw_refresh, expires_in=settings.access_token_minutes * 60
    )
    return tokens, stored


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "org"


def _unique(base: str, exists, max_len: int, sep: str = "") -> str:
    """base, base2, base3, ... until `exists(candidate)` is False."""
    if not exists(base):
        return base
    n = 2
    while True:
        suffix = f"{sep}{n}"
        candidate = base[: max_len - len(suffix)] + suffix
        if not exists(candidate):
            return candidate
        n += 1


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.accounts = UserAccountRepository(db)
        self.orgs = OrganizationRepository(db)
        self.refresh_tokens = RefreshTokenRepository(db)

    # ---------- signup / login ----------

    def signup(self, data: SignupRequest) -> TokenResponse:
        """Create a new organization and its first user (the owner)."""
        if self.accounts.email_taken(data.email):
            raise Conflict("An account with this email already exists", code="email_taken")
        if self.orgs.prefix_exists(data.tracking_prefix):
            raise Conflict("This tracking prefix is already used by another organization", code="prefix_taken")

        org = self.orgs.add(
            Organization(
                name=data.organization_name,
                slug=_unique(_slugify(data.organization_name), self.orgs.slug_exists, max_len=80, sep="-"),
                tracking_prefix=data.tracking_prefix,
                # 14-day free trial, saved in the same transaction as the org and owner.
                # TODO(Phase 7): create a real trial Subscription row instead of this column.
                trial_ends_at=utcnow() + timedelta(days=get_settings().trial_days),
            )
        )
        user = User(
            organization_id=org.id,
            full_name=data.full_name,
            email=data.email,
            hashed_password=hash_password(data.password),
            role=UserRole.OWNER,
            last_login_at=utcnow(),
        )
        self.db.add(user)
        self.db.flush()
        tokens, _ = issue_tokens(self.db, user)
        log_action(
            self.db,
            organization_id=org.id,
            user_id=user.id,
            action="user.signup",
            entity_type="user",
            entity_id=user.id,
            details={"organization_name": org.name, "email": user.email},
        )
        self.db.commit()
        log.info("signup", extra={"extra_fields": {"organization_id": str(org.id), "user_id": str(user.id)}})
        enqueue(
            "send_email",
            template="welcome",
            context={
                "to": user.email,
                "user_name": user.full_name,
                "org_name": org.name,
                "link_url": get_settings().frontend_url,
            },
        )
        return tokens

    def login(self, email: str, password: str) -> TokenResponse:
        user = self.accounts.get_by_email(email)
        if user is None:
            dummy_verify(password)  # same delay as a real check, so attackers can't spot valid emails
            raise Unauthorized("Wrong email or password", code="invalid_credentials")
        if not verify_password(password, user.hashed_password):
            # Record failed attempts on a real account (helps spot someone guessing passwords).
            # Unknown emails aren't recorded: they belong to no organization.
            self._audit_login(user, "user.login_failed")
            self.db.commit()
            raise Unauthorized("Wrong email or password", code="invalid_credentials")
        if not user.is_active:
            raise Forbidden("This account has been deactivated. Ask your administrator.", code="account_inactive")
        if not user.organization.is_active:
            raise Forbidden("This organization has been suspended", code="organization_inactive")
        user.last_login_at = utcnow()
        tokens, _ = issue_tokens(self.db, user)
        self._audit_login(user, "user.login")
        self.db.commit()
        return tokens

    def _audit_login(self, user: User, action: str) -> None:
        log_action(
            self.db,
            organization_id=user.organization_id,
            user_id=user.id,
            action=action,
            entity_type="user",
            entity_id=user.id,
            details={"email": user.email},
        )

    # ---------- refresh / logout ----------

    def refresh(self, raw_token: str) -> TokenResponse:
        """Swap a refresh token for a NEW pair. The old refresh token stops working (rotation)."""
        invalid = Unauthorized("Invalid or expired refresh token. Please log in again.", code="invalid_refresh_token")
        stored = self.refresh_tokens.get_by_hash(hash_token(raw_token))
        if stored is None:
            raise invalid
        if stored.revoked:
            if stored.replaced_by_id is not None:
                # This token was already swapped once. Seeing it again means a copy was stolen:
                # end the whole login session (family) for safety.
                self.refresh_tokens.revoke_family(stored.family_id)
                self.db.commit()
                log.warning("refresh token reuse detected", extra={"extra_fields": {"user_id": str(stored.user_id)}})
            raise invalid
        if as_utc(stored.expires_at) < utcnow():
            raise invalid
        user = self.accounts.get_by_id(stored.user_id)
        if user is None or not user.is_active or not user.organization.is_active:
            raise invalid

        tokens, new = issue_tokens(self.db, user, family_id=stored.family_id)
        stored.revoked = True
        stored.replaced_by_id = new.id
        self.db.commit()
        return tokens

    def logout(self, raw_token: str) -> None:
        """End this login session: revoke the refresh token and its whole family."""
        stored = self.refresh_tokens.get_by_hash(hash_token(raw_token))
        if stored is not None:
            self.refresh_tokens.revoke_family(stored.family_id)
            self.db.commit()

    # ---------- forgotten password ----------

    def forgot_password(self, email: str) -> None:
        """Create a reset link if the account exists. The caller always answers 200 either way."""
        user = self.accounts.get_by_email(email)
        if user is None or not user.is_active:
            return
        raw = new_opaque_token()
        PasswordResetRepository(self.db).add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_token(raw),
                expires_at=utcnow() + timedelta(minutes=get_settings().password_reset_minutes),
            )
        )
        self.db.commit()
        link = f"{get_settings().frontend_url}/reset-password?token={raw}"
        # Emailed in the background. With EMAIL_BACKEND=console the email (and link) is printed.
        enqueue(
            "send_email",
            template="password_reset",
            context={
                "to": user.email,
                "user_name": user.full_name,
                "org_name": user.organization.name,
                "org_logo_url": user.organization.logo_url,
                "link_url": link,
                "minutes": get_settings().password_reset_minutes,
            },
        )

    def reset_password(self, raw_token: str, new_password: str) -> None:
        stored = PasswordResetRepository(self.db).get_by_hash(hash_token(raw_token))
        if stored is None or stored.used_at is not None or as_utc(stored.expires_at) < utcnow():
            raise AppError("This reset link is invalid or has expired", code="invalid_reset_token")
        user = self.accounts.get_by_id(stored.user_id)
        if user is None or not user.is_active:
            raise AppError("This reset link is invalid or has expired", code="invalid_reset_token")
        user.hashed_password = hash_password(new_password)
        stored.used_at = utcnow()
        # Log out every device: whoever knew the old password shouldn't stay logged in.
        self.refresh_tokens.revoke_all_for_user(user.id)
        self.db.commit()
