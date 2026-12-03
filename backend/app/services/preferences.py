"""Reading and changing a user's own notification preferences (and SMS phone number)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.integrations.sms import normalize_ghana_phone
from app.models.notification_preference import NotificationPreference
from app.models.organization import Organization
from app.models.user import User
from app.schemas.preferences import EventChannels, PreferencesOut, PreferencesUpdate
from app.services.notifications import preferences_for


def get_preferences(db: Session, user: User) -> PreferencesOut:
    org = db.get(Organization, user.organization_id)
    prefs = preferences_for(db, user)
    return PreferencesOut(
        phone=user.phone,
        sms_enabled_for_organization=org.sms_enabled,
        preferences=[EventChannels(event=e, **channels) for e, channels in prefs.items()],
    )


def update_preferences(db: Session, user: User, data: PreferencesUpdate) -> PreferencesOut:
    if "phone" in data.model_fields_set:
        if data.phone in (None, ""):
            user.phone = None
        else:
            phone = normalize_ghana_phone(data.phone)
            if phone is None:
                raise AppError(
                    "That isn't a valid Ghana mobile number. Use a number like 0241234567.", code="invalid_phone"
                )
            user.phone = phone
    current = preferences_for(db, user)
    for change in data.preferences:
        row = db.scalars(
            select(NotificationPreference).where(
                NotificationPreference.user_id == user.id, NotificationPreference.event == change.event.value
            )
        ).first()
        merged = {**current[change.event], **change.model_dump(exclude_none=True, exclude={"event"})}
        if row is None:
            row = NotificationPreference(
                organization_id=user.organization_id, user_id=user.id, event=change.event.value
            )
            db.add(row)
        row.in_app, row.email, row.sms = merged["in_app"], merged["email"], merged["sms"]
    db.commit()
    return get_preferences(db, user)
