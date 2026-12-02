"""/api/v1/auth/... : signup, login, tokens, passwords, "who am I"."""

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.permissions import get_current_user
from app.core.rate_limit import limiter
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    RefreshRequest,
    ResetPasswordRequest,
    SignupRequest,
    TokenResponse,
)
from app.schemas.common import Message
from app.schemas.user import MeOut
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", response_model=TokenResponse, status_code=201)
@limiter.limit(lambda: get_settings().rate_limit_signup)
def signup(request: Request, data: SignupRequest, db: Session = Depends(get_db)):
    """Create a new organization and its owner account. Returns login tokens."""
    return AuthService(db).signup(data)


@router.post("/login", response_model=TokenResponse)
@limiter.limit(lambda: get_settings().rate_limit_login)
def login(request: Request, data: LoginRequest, db: Session = Depends(get_db)):
    return AuthService(db).login(data.email, data.password)


@router.post("/refresh", response_model=TokenResponse)
def refresh(data: RefreshRequest, db: Session = Depends(get_db)):
    """Swap your refresh token for a new access + refresh token. The old refresh token stops working."""
    return AuthService(db).refresh(data.refresh_token)


@router.post("/logout", status_code=204)
def logout(data: RefreshRequest, db: Session = Depends(get_db)):
    AuthService(db).logout(data.refresh_token)
    return Response(status_code=204)


@router.post("/forgot-password", response_model=Message)
@limiter.limit(lambda: get_settings().rate_limit_forgot_password)
def forgot_password(request: Request, data: ForgotPasswordRequest, db: Session = Depends(get_db)):
    AuthService(db).forgot_password(data.email)
    # Same answer whether or not the email exists, so nobody can test which emails have accounts.
    return Message(message="If that email has an account, a reset link has been sent.")


@router.post("/reset-password", response_model=Message)
def reset_password(data: ResetPasswordRequest, db: Session = Depends(get_db)):
    AuthService(db).reset_password(data.token, data.new_password)
    return Message(message="Your password has been changed. Please log in.")


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(get_current_user)):
    return user
