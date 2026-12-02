"""Database access for notifications. A user only ever reaches their OWN notifications."""

import uuid

from sqlalchemy import func, select, update

from app.models.notification import Notification
from app.models.user import User
from app.repositories.base import TenantRepository


class NotificationRepository(TenantRepository[Notification]):
    model = Notification
    not_found_message = "Notification not found"

    def __init__(self, db, tenant, user: User):
        super().__init__(db, tenant)
        self.user = user

    def query(self):
        # Organization filter (from the base class) + "only mine".
        return super().query().where(Notification.user_id == self.user.id)

    def page(self, page: int, size: int):
        # Unread first, then newest first.
        order = (Notification.is_read.asc(), Notification.created_at.desc())
        stmt = self.query()
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        items = list(self.db.scalars(stmt.order_by(*order).offset((page - 1) * size).limit(size)))
        return items, total

    def unread_count(self) -> int:
        stmt = self.query().where(Notification.is_read.is_(False))
        return self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0

    def mark_all_read(self) -> int:
        ids = self.query().where(Notification.is_read.is_(False)).with_only_columns(Notification.id)
        result = self.db.execute(update(Notification).where(Notification.id.in_(ids)).values(is_read=True))
        return result.rowcount

    def get_mine_or_404(self, notification_id: uuid.UUID) -> Notification:
        return self.get_or_404(notification_id)
