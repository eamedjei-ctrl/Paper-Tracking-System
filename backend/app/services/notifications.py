"""Sending notifications, through pluggable "channels".

    notify(db, Notice(...))  ->  NotificationDispatcher  ->  every channel's send()

Today there is one channel: InAppChannel (saves a row the user sees under the bell icon).
Phase 6 adds e.g. EmailChannel and SmsChannel: write a class with a `send(db, notice)` method
and add it to `default_channels()`. Nothing that calls notify() has to change.

Notifications are sent AFTER the main change has been committed, in their own small
transaction. If a channel fails (say the SMS provider is down), the error is logged and the
transfer/acknowledgement itself is NOT undone.
"""

import logging
import uuid
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy.orm import Session

from app.models.notification import Notification

log = logging.getLogger("app.notifications")


@dataclass(frozen=True)
class Notice:
    """One message for one user, independent of how it's delivered."""

    organization_id: uuid.UUID
    user_id: uuid.UUID
    type: str  # e.g. "transfer_received"
    title: str
    message: str
    link: str | None = None


class NotificationChannel(Protocol):
    """Anything with a send(db, notice) method can be a channel."""

    name: str

    def send(self, db: Session, notice: Notice) -> None: ...


class InAppChannel:
    name = "in_app"

    def send(self, db: Session, notice: Notice) -> None:
        db.add(
            Notification(
                organization_id=notice.organization_id,
                user_id=notice.user_id,
                type=notice.type,
                title=notice.title,
                message=notice.message,
                link=notice.link,
            )
        )
        db.commit()


def default_channels() -> list[NotificationChannel]:
    return [InAppChannel()]  # TODO(Phase 6): + EmailChannel(), SmsChannel()


class NotificationDispatcher:
    def __init__(self, channels: list[NotificationChannel] | None = None):
        self.channels = channels if channels is not None else default_channels()

    def send(self, db: Session, notice: Notice) -> None:
        for channel in self.channels:
            try:
                channel.send(db, notice)
            except Exception:  # one broken channel must not break the others, or the request
                db.rollback()
                log.exception("notification failed", extra={"extra_fields": {"channel": channel.name}})


def notify(db: Session, notice: Notice) -> None:
    """Send one notice through every channel. Call only AFTER committing the main change."""
    NotificationDispatcher().send(db, notice)
