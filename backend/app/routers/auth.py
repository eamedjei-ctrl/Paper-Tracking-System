"""/api/auth/* — create an account, sign in, reset a password."""
import logging
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..deps import Caller, require_user
from ..errors import ApiError
from ..models import PasswordReset, Profile, Subscription, User, utcnow
from ..security import check_password, hash_password, hash_reset_token, make_token, new_reset_token

router = APIRouter(prefix="/auth")
log = logging.getLogger("papertrail.auth")

Email = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
Password = Annotated[str, StringConstraints(min_length=8, max_length=200)]


class SignUp(BaseModel):
    email: Email
    password: Password
    name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = ""


class SignIn(BaseModel):
    email: Email
    password: Annotated[str, StringConstraints(min_length=1, max_length=200)]


class ResetRequest(BaseModel):
    email: Email


class ResetConfirm(BaseModel):
    token: Annotated[str, StringConstraints(min_length=10, max_length=200)]
    password: Password


def _session(user: User) -> dict:
    return {"token": make_token(user.id, user.token_version), "email": user.email}


@router.post("/sign-up")
def sign_up(body: SignUp, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.email == body.email)):
        raise ApiError(409, "An account with this email already exists. Try signing in.")
    user = User(email=body.email, password_hash=hash_password(body.password), last_sign_in_at=utcnow())
    db.add(user)
    db.flush()  # gives user.id
    db.add_all([Profile(id=user.id, name=body.name), Subscription(user_id=user.id)])
    db.commit()
    return _session(user)


@router.post("/sign-in")
def sign_in(body: SignIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email))
    if not user or not check_password(body.password, user.password_hash):
        raise ApiError(401, "Email or password is incorrect.")  # same message either way: don't reveal which emails exist
    prof = db.get(Profile, user.id)
    if prof and prof.blocked_at:
        raise ApiError(403, "This account has been blocked. Contact support if you think this is a mistake.")
    user.last_sign_in_at = utcnow()
    db.commit()
    return _session(user)


@router.get("/me")
def me(c: Caller = Depends(require_user)):
    return {"id": c.id, "email": c.email}


@router.post("/sign-out-everywhere")
def sign_out_everywhere(c: Caller = Depends(require_user)):
    c.user.token_version += 1
    c.db.commit()
    return {"ok": True}


@router.post("/reset")
def request_reset(body: ResetRequest, db: Session = Depends(get_db)):
    """Always answers ok, so nobody can probe which emails have accounts."""
    user = db.scalar(select(User).where(User.email == body.email))
    if user:
        token, token_hash = new_reset_token()
        db.add(PasswordReset(token_hash=token_hash, user_id=user.id, expires_at=utcnow() + timedelta(hours=1)))
        db.commit()
        link = f"{get_settings().app_url}/auth/update-password?token={token}"
        # TODO: send by email (e.g. SMTP or Resend). Until then the link is printed in the server log.
        log.warning("Password reset link for %s: %s", user.email, link)
    return {"ok": True}


@router.post("/reset/confirm")
def confirm_reset(body: ResetConfirm, db: Session = Depends(get_db)):
    row = db.get(PasswordReset, hash_reset_token(body.token))
    expires = row.expires_at.replace(tzinfo=row.expires_at.tzinfo or timezone.utc) if row else None
    if not row or expires < datetime.now(timezone.utc):
        raise ApiError(400, "This reset link has expired. Request a new one.")
    user = db.get(User, row.user_id)
    user.password_hash = hash_password(body.password)
    user.token_version += 1  # signs out every old session
    db.delete(row)
    db.commit()
    return _session(user)
