"""Request/response shapes for /auth endpoints."""

from pydantic import BaseModel, Field

from app.schemas.common import Email, Password
from app.schemas.organization import TRACKING_PREFIX_PATTERN


class SignupRequest(BaseModel):
    organization_name: str = Field(min_length=2, max_length=200, examples=["Kido Ltd"])
    # Start of your tracking numbers: 2-10 uppercase letters/digits, unique on the platform.
    tracking_prefix: str = Field(pattern=TRACKING_PREFIX_PATTERN, examples=["KIDO"])
    full_name: str = Field(min_length=2, max_length=200, examples=["Ama Mensah"])
    email: Email
    password: Password


class LoginRequest(BaseModel):
    email: Email
    password: str = Field(max_length=200)


class RefreshRequest(BaseModel):
    # Leave out when using the refresh cookie (website); send it for apps that store it themselves.
    refresh_token: str | None = Field(None, max_length=200)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds until the access token expires


class ForgotPasswordRequest(BaseModel):
    email: Email


class ResetPasswordRequest(BaseModel):
    token: str = Field(max_length=200)
    new_password: Password
