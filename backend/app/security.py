"""Passwords and login tokens.

- Passwords are never stored: only a bcrypt hash, which can be checked but not reversed.
- After sign-in the client gets a JWT (a signed token). It sends it back on every request as
  `Authorization: Bearer <token>`. Changing the password bumps token_version, which voids old tokens.
"""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from .config import get_settings


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode()[:72], bcrypt.gensalt()).decode()


def check_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode()[:72], hashed.encode())
    except ValueError:
        return False


def make_token(user_id: str, version: int, kind: str = "session", minutes: int | None = None, **extra) -> str:
    s = get_settings()
    exp = datetime.now(timezone.utc) + (timedelta(minutes=minutes) if minutes else timedelta(days=s.token_days))
    return jwt.encode({"sub": user_id, "v": version, "kind": kind, "exp": exp, **extra}, s.jwt_secret, algorithm="HS256")


def read_token(token: str, kind: str = "session") -> dict | None:
    try:
        data = jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
    return data if data.get("kind") == kind else None


def new_reset_token() -> tuple[str, str]:
    """Returns (token to email, hash to store). Only the hash goes in the database."""
    t = secrets.token_urlsafe(32)
    return t, hashlib.sha256(t.encode()).hexdigest()


def hash_reset_token(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()
