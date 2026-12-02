"""/api/v1/notifications : YOUR in-app notifications (the bell icon). You never see anyone else's."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user
from app.core.tenancy import Tenant, get_tenant
from app.db.session import get_db
from app.models.user import User
from app.repositories.notification import NotificationRepository
from app.schemas.common import Message, Page, PageParams
from app.schemas.notification import NotificationOut, UnreadCount

router = APIRouter(prefix="/notifications", tags=["notifications"])


def _repo(
    me: User = Depends(get_current_user), db: Session = Depends(get_db), tenant: Tenant = Depends(get_tenant)
) -> NotificationRepository:
    return NotificationRepository(db, tenant, me)


@router.get("", response_model=Page[NotificationOut])
def list_notifications(params: PageParams = Depends(), repo: NotificationRepository = Depends(_repo)):
    """Unread first, then newest first."""
    items, total = repo.page(params.page, params.size)
    return Page(items=items, total=total, page=params.page, size=params.size)


@router.get("/unread-count", response_model=UnreadCount)
def unread_count(repo: NotificationRepository = Depends(_repo)):
    return UnreadCount(unread=repo.unread_count())


@router.patch("/{notification_id}/read", response_model=NotificationOut)
def mark_read(notification_id: uuid.UUID, repo: NotificationRepository = Depends(_repo)):
    n = repo.get_mine_or_404(notification_id)  # someone else's -> 404
    n.is_read = True
    repo.db.commit()
    return n


@router.post("/read-all", response_model=Message)
def mark_all_read(repo: NotificationRepository = Depends(_repo)):
    count = repo.mark_all_read()
    repo.db.commit()
    return Message(message=f"Marked {count} notification(s) as read")
