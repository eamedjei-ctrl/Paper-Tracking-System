"""Every model must be imported here, so Alembic sees all tables when it builds migrations.

(Phase 2 adds Organization, User, ... ; for now there are no tables yet.)
"""

from app.db.base import Base  # noqa: F401
