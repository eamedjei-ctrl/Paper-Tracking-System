"""The audit hook: call log_action() whenever something important changes.

It only ADDS the row to the current transaction; it does not commit. So the audit row is saved
together with the change itself, or (if something fails) neither is saved.
The caller's IP address and user agent are filled in automatically from the current request
(see app/core/request_context.py), so callers don't need to pass them.

Actions logged (entity_type in brackets):
  user.signup, user.login, user.login_failed, user.updated, user.role_changed, user.deleted  [user]
  invitation.created, invitation.accepted, invitation.revoked                                 [invitation]
  department.created / updated / deleted                                                      [department]
  document.created / updated / status_changed / deleted                                       [document]
  movement.transferred / acknowledged / rejected / cancelled                                  [movement]
Read them with GET /api/v1/audit-logs (admins) or GET /api/v1/documents/{id}/audit.
"""

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.request_context import current_request_info
from app.models.audit_log import AuditLog


def log_action(
    db: Session,
    *,
    organization_id: uuid.UUID,
    user_id: uuid.UUID | None,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID | None,
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> AuditLog:
    request = current_request_info()
    entry = AuditLog(
        organization_id=organization_id,
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details or {},
        ip_address=ip_address or request.ip_address,
        user_agent=user_agent or request.user_agent,
    )
    db.add(entry)
    return entry


def jsonable(d: dict[str, Any]) -> dict[str, Any]:
    """Make values safe to store as JSON (UUIDs, dates and enums become plain text)."""
    return {k: v if v is None or isinstance(v, bool | int | float) else str(v) for k, v in d.items()}
