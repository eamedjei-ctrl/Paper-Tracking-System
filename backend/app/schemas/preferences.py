"""Shapes for GET/PATCH /users/me/notification-preferences."""

from pydantic import BaseModel, Field

from app.models.enums import NotificationEvent


class EventChannels(BaseModel):
    event: NotificationEvent
    in_app: bool
    email: bool
    sms: bool


class EventChannelsUpdate(BaseModel):
    """Send only the switches you change, e.g. {"event": "overdue", "sms": false}."""

    event: NotificationEvent
    in_app: bool | None = None
    email: bool | None = None
    sms: bool | None = None


class PreferencesOut(BaseModel):
    phone: str | None  # stored as 233XXXXXXXXX
    sms_enabled_for_organization: bool  # if false, no SMS is sent whatever you choose
    preferences: list[EventChannels]


class PreferencesUpdate(BaseModel):
    # Ghana mobile number, e.g. "0241234567". Send "" or null to remove it.
    phone: str | None = Field(None, max_length=30)
    preferences: list[EventChannelsUpdate] = []
