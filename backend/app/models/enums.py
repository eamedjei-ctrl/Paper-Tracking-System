"""Fixed lists of values used by several tables."""

import enum


class UserRole(enum.StrEnum):
    """What a user may do inside their organization. Highest first."""

    OWNER = "owner"  # everything, including billing and making other owners
    ADMIN = "admin"  # manage users, departments, settings
    STAFF = "staff"  # day-to-day work with documents
    VIEWER = "viewer"  # read only


# Higher number = more power. Used by require_role() in app/core/permissions.py.
ROLE_RANK = {UserRole.VIEWER: 0, UserRole.STAFF: 1, UserRole.ADMIN: 2, UserRole.OWNER: 3}
