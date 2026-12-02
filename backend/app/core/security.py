"""Passwords and tokens: the small, careful building blocks of login.

- Passwords are hashed with bcrypt (one-way: we can check a password, never read it back).
- Access tokens are JWTs: signed little JSON packets that say "this is user X of org Y,
  role Z, valid for 15 minutes". The server can verify them without a database lookup.
- Refresh / invitation / password-reset tokens are long random strings. We store only their
  SHA-256 hash, so someone who steals a copy of the database still can't use them.
"""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.core.config import get_settings
from app.core.exceptions import Unauthorized

ALGORITHM = "HS256"


# ---------- passwords ----------


def _password_bytes(password: str) -> bytes:
    # bcrypt only looks at the first 72 bytes and the newest version refuses longer input,
    # so we cut it ourselves (the schemas already limit passwords to 72 characters).
    return password.encode("utf-8")[:72]


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=get_settings().bcrypt_rounds)
    return bcrypt.hashpw(_password_bytes(password), salt).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(_password_bytes(password), hashed.encode("utf-8"))
    except ValueError:  # a broken hash in the database: treat as "wrong password"
        return False


# A real hash of a random password. When someone logs in with an unknown email we still
# check against this, so the answer takes the same time and doesn't reveal which emails exist.
_DUMMY_HASH: str | None = None


def dummy_verify(password: str) -> None:
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = hash_password(secrets.token_urlsafe(16))
    verify_password(password, _DUMMY_HASH)


# ---------- access tokens (JWT) ----------


def create_access_token(*, user_id: uuid.UUID, organization_id: uuid.UUID, role: str) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    claims = {
        "sub": str(user_id),  # "subject" = who this token is about
        "organization_id": str(organization_id),
        "role": role,
        "type": "access",
        "iat": now,  # issued at
        "exp": now + timedelta(minutes=settings.access_token_minutes),  # expires at
    }
    return jwt.encode(claims, settings.jwt_secret, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Return the claims, or raise 401 if the token is fake, changed, or expired."""
    try:
        claims = jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=[ALGORITHM],
            options={"require": ["exp", "sub", "organization_id"]},
        )
    except jwt.ExpiredSignatureError as e:
        raise Unauthorized("Your session has expired. Please log in again.", code="token_expired") from e
    except jwt.InvalidTokenError as e:
        raise Unauthorized("Invalid access token", code="invalid_token") from e
    if claims.get("type") != "access":
        raise Unauthorized("Invalid access token", code="invalid_token")
    return claims


# ---------- opaque random tokens ----------


def new_opaque_token() -> str:
    """A long random string (about 256 bits) that is impossible to guess."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """SHA-256 is fine here (unlike for passwords) because the token itself is already random."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
