"""Tenant isolation: the rule that one organization can NEVER see another's data.

How it is enforced (in one place, so no endpoint can forget):

1. `get_tenant` (a FastAPI dependency) reads the organization from the logged-in user.
   It never comes from the URL or request body, so a user can't ask for another org.
2. Every repository for organization-owned data extends `TenantRepository`
   (app/repositories/base.py), which takes a Tenant and adds
   `WHERE organization_id = <tenant>` (and "not soft-deleted") to EVERY query.
3. A record from another organization therefore simply isn't found -> 404 Not Found.
   (404, not 403, so we don't even reveal that the record exists.)
"""

import uuid
from dataclasses import dataclass

from fastapi import Depends

from app.core.permissions import get_current_user
from app.models.user import User


@dataclass(frozen=True)
class Tenant:
    """Which organization the current request is working inside."""

    organization_id: uuid.UUID


def get_tenant(user: User = Depends(get_current_user)) -> Tenant:
    return Tenant(organization_id=user.organization_id)
