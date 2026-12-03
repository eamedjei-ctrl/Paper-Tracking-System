"""Request/response shapes for organizations."""

import uuid
from datetime import datetime
from zoneinfo import available_timezones

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

# 2-10 uppercase letters/digits, e.g. "KIDO" or "GES2"
TRACKING_PREFIX_PATTERN = r"^[A-Z0-9]{2,10}$"


class OrganizationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # lets us build it straight from a database row

    id: uuid.UUID
    name: str
    slug: str
    tracking_prefix: str
    logo_url: str | None
    phone: str | None
    email: str | None
    timezone: str
    is_active: bool
    trial_ends_at: datetime | None
    public_tracking_enabled: bool
    storage_bytes_used: int
    sms_enabled: bool
    created_at: datetime


class OrganizationUpdate(BaseModel):
    """PATCH: send only the fields you want to change."""

    name: str | None = Field(None, min_length=2, max_length=200)
    logo_url: str | None = Field(None, max_length=500)
    phone: str | None = Field(None, max_length=30)
    email: EmailStr | None = None
    timezone: str | None = None
    public_tracking_enabled: bool | None = None  # turn the public tracking page on/off
    sms_enabled: bool | None = None  # allow SMS notifications (they cost money)

    @field_validator("timezone")
    @classmethod
    def _known_timezone(cls, v: str | None) -> str | None:
        if v is not None and v not in available_timezones():
            raise ValueError("Unknown timezone, use a name like 'Africa/Accra'")
        return v
