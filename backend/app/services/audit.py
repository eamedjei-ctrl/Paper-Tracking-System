"""The audit hook: call log_action() whenever something important changes.

It only ADDS the row to the current transaction; it does not commit. So the audit row is saved
together with the change itself, or (if something fails) neither is saved.
Phase 4 adds more actions and the endpoints to read the log.
"""

import uuid
from typing import Any

from sqlalchemy.orm import Session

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
) -> AuditLog:
    entry = AuditLog(
        organization_id=organization_id,
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details or {},
        ip_address=ip_address,
    )
    db.add(entry)
    return entry


def jsonable(d: dict[str, Any]) -> dict[str, Any]:
    """Make values safe to store as JSON (UUIDs, dates and enums become plain text)."""
    return {k: v if v is None or isinstance(v, bool | int | float) else str(v) for k, v in d.items()}
