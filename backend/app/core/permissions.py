"""Who is calling, and are they allowed?

- get_current_user: reads "Authorization: Bearer <access token>", checks it, loads the user.
- require_role("admin"): only users with that role OR HIGHER may continue.
  Hierarchy: owner > admin > staff > viewer.
- require_superadmin: platform staff only (a separate flag, not a role inside an organization).

Example:
    @router.get("/users")
    def list_users(user: User = Depends(require_role("admin"))): ...
"""

import uuid

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import Forbidden, Unauthorized
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.enums import ROLE_RANK, UserRole
from app.models.user import User
from app.repositories.user import UserAccountRepository

# Adds the "Authorize" button to /docs where you paste an access token.
bearer_scheme = HTTPBearer(auto_error=False, description="Paste the access_token from /auth/login or /auth/signup")


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if creds is None:
        raise Unauthorized("Please log in (missing access token)", code="not_authenticated")
    claims = decode_access_token(creds.credentials)
    try:
        user_id = uuid.UUID(claims["sub"])
    except ValueError as e:
        raise Unauthorized("Invalid access token", code="invalid_token") from e

    user = UserAccountRepository(db).get_by_id(user_id)
    # The user may have been deactivated/deleted, or moved, since the token was issued.
    if user is None or not user.is_active or str(user.organization_id) != claims["organization_id"]:
        raise Unauthorized("Your account is not active. Please log in again.", code="invalid_token")
    if not user.organization.is_active:
        raise Forbidden("This organization has been suspended", code="organization_inactive")
    return user


def has_role(user: User, minimum: UserRole | str) -> bool:
    return ROLE_RANK[UserRole(user.role)] >= ROLE_RANK[UserRole(minimum)]


def require_role(minimum: UserRole | str):
    """Build a dependency that allows `minimum` role and everything above it."""
    minimum = UserRole(minimum)

    def checker(user: User = Depends(get_current_user)) -> User:
        if not has_role(user, minimum):
            raise Forbidden(f"You need the '{minimum.value}' role or higher to do this")
        return user

    return checker


def require_superadmin(user: User = Depends(get_current_user)) -> User:
    if not user.is_superadmin:
        raise Forbidden("Platform administrators only")
    return user
