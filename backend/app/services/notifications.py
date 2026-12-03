"""ONE function to tell a user about something: notify(db, user, event, data).

    notify(db, kofi, NotificationEvent.DOCUMENT_SENT, {"tracking_number": ..., "title": ..., ...})

It looks at Kofi's preferences for that event and uses each channel he has switched on:
- in_app : a row in the notifications table (the bell icon), saved right away
- email  : queued for the worker (app/workers/queue.py), sent in the background
- sms    : queued too, but only if the ORGANIZATION allows SMS (sms_enabled) and Kofi has a
           valid Ghana phone number

Defaults (when a user hasn't changed anything): in-app ON and email ON for every event;
SMS ON only for "document sent to you" and "overdue" (SMS costs money).

Call notify() only AFTER the main change has been committed. It never raises: a broken email or
SMS provider is logged and ignored, so it can never undo a transfer.

Adding a new channel later (e.g. WhatsApp): write a class with a `send(...)` method like the
ones below and add it to CHANNELS.
"""

import logging
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.integrations.sms import fit_sms, normalize_ghana_phone
from app.models.enums import NotificationEvent as E
from app.models.notification import Notification
from app.models.notification_preference import NotificationPreference
from app.models.organization import Organization
from app.models.user import User
from app.workers.queue import enqueue

log = logging.getLogger("app.notifications")

CHANNEL_NAMES = ("in_app", "email", "sms")


def default_channels(event: E) -> dict[str, bool]:
    return {"in_app": True, "email": True, "sms": event in (E.DOCUMENT_SENT, E.OVERDUE)}


# What each event says. {placeholders} are filled from `data`.
TEXTS: dict[E, dict[str, str]] = {
    E.DOCUMENT_SENT: {
        "title": "Document sent to you",
        "message": "{sender} sent you {title} ({tracking_number})",
        "sms": "Paper Tracker: {tracking_number} '{short_title}' was sent to you by {sender_short}. "
        "Please confirm receipt.",
    },
    E.TRANSFER_ACKNOWLEDGED: {
        "title": "Receipt confirmed",
        "message": "{receiver} confirmed receipt of {tracking_number}",
        "sms": "Paper Tracker: {receiver_short} confirmed receipt of {tracking_number}.",
    },
    E.TRANSFER_REJECTED: {
        "title": "Transfer rejected",
        "message": "{receiver} rejected {tracking_number}: {reason}",
        "sms": "Paper Tracker: {receiver_short} rejected {tracking_number}. You still hold it.",
    },
    E.TRANSFER_CANCELLED: {
        "title": "Transfer cancelled",
        "message": "{sender} cancelled sending {tracking_number} to you",
        "sms": "Paper Tracker: {sender_short} cancelled sending {tracking_number} to you.",
    },
    E.OVERDUE: {
        "title": "Document overdue",
        "message": "{tracking_number} {title} is {days_overdue} day(s) overdue",
        "sms": "Paper Tracker: {tracking_number} '{short_title}' is {days_overdue} day(s) overdue. Please act on it.",
    },
    E.UNACKNOWLEDGED_REMINDER: {
        "title": "Please confirm receipt",
        "message": "{sender} sent you {tracking_number} {hours} hours ago. Please confirm receipt.",
        "sms": "Paper Tracker: please confirm receipt of {tracking_number} sent by {sender_short}.",
    },
    E.WEEKLY_SUMMARY: {
        "title": "Weekly summary",
        "message": "This week: {created} new, {completed} completed, {overdue} overdue, "
        "{pending_acks} awaiting receipt",
        "sms": "Paper Tracker weekly: {created} new, {completed} completed, {overdue} overdue.",
    },
}


class _Blank(dict):
    def __missing__(self, key):
        return ""


def short_name(full_name: str | None) -> str:
    """'Kwame Mensah' -> 'K. Mensah' (keeps SMS short)."""
    parts = (full_name or "").split()
    if len(parts) < 2:
        return full_name or ""
    return f"{parts[0][0]}. {parts[-1]}"


@dataclass
class Message:
    """One event, ready for any channel."""

    user: User
    organization: Organization
    event: E
    title: str
    text: str
    sms_text: str
    link: str | None
    data: dict[str, Any]


# ---------------- channels ----------------


class InAppChannel:
    name = "in_app"

    def send(self, db: Session, msg: Message) -> None:
        db.add(
            Notification(
                organization_id=msg.organization.id,
                user_id=msg.user.id,
                type=msg.event.value,
                title=msg.title,
                message=msg.text,
                link=msg.link,
            )
        )
        db.commit()


class EmailChannel:
    name = "email"

    def send(self, db: Session, msg: Message) -> None:
        context = {
            **{k: v for k, v in msg.data.items() if isinstance(v, str | int | float | bool) or v is None},
            "to": msg.user.email,
            "user_name": msg.user.full_name,
            "org_name": msg.organization.name,
            "org_logo_url": msg.organization.logo_url,
            "link_url": f"{get_settings().frontend_url.rstrip('/')}{msg.link or ''}",
        }
        enqueue("send_email", template=msg.event.value, context=context)


class SmsChannel:
    name = "sms"

    def send(self, db: Session, msg: Message) -> None:
        if not msg.organization.sms_enabled:
            return  # the organization hasn't switched SMS on
        phone = normalize_ghana_phone(msg.user.phone)
        if phone is None:
            return  # no (valid) number
        enqueue("send_sms", organization_id=str(msg.organization.id), to=phone, text=fit_sms(msg.sms_text))


CHANNELS = {"in_app": InAppChannel(), "email": EmailChannel(), "sms": SmsChannel()}


# ---------------- preferences ----------------


def preferences_for(db: Session, user: User) -> dict[E, dict[str, bool]]:
    """Every event -> {"in_app", "email", "sms"}, defaults overlaid with the user's own choices."""
    prefs = {e: default_channels(e) for e in E}
    rows = db.scalars(select(NotificationPreference).where(NotificationPreference.user_id == user.id))
    for row in rows:
        if row.event in E.__members__.values():
            prefs[E(row.event)] = {"in_app": row.in_app, "email": row.email, "sms": row.sms}
    return prefs


# ---------------- the one entry point ----------------


def notify(db: Session, user: User | None, event: E, data: dict[str, Any]) -> None:
    """Tell `user` about `event` on every channel they want. Never raises."""
    if user is None or not user.is_active or user.deleted_at is not None:
        return
    try:
        organization = db.get(Organization, user.organization_id)
        values = _Blank({**data, "short_title": _short(str(data.get("title", "")), 40)})
        texts = TEXTS[event]
        msg = Message(
            user=user,
            organization=organization,
            event=event,
            title=texts["title"].format_map(values),
            text=texts["message"].format_map(values),
            sms_text=texts["sms"].format_map(values),
            link=data.get("link"),
            data=data,
        )
        wanted = preferences_for(db, user)[event]
    except Exception:
        log.exception("could not prepare notification", extra={"extra_fields": {"event": str(event)}})
        return
    for name, channel in CHANNELS.items():
        if not wanted.get(name):
            continue
        try:
            channel.send(db, msg)
        except Exception:  # one broken channel must not stop the others, nor the request
            db.rollback()
            log.exception("notification channel failed", extra={"extra_fields": {"channel": name}})


def _short(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"
