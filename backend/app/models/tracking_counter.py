"""One row per (organization, year) remembering the last tracking number handed out.

Example: (KNUST's id, 2026, last_value=42) means the next document is KNUST-2026-0043.
How we make sure two people never get the same number: see app/services/tracking.py.
"""

import uuid

from sqlalchemy import ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class TrackingCounter(Base):
    __tablename__ = "tracking_counters"

    # Composite primary key: the pair (organization_id, year) is unique.
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), primary_key=True)
    year: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    last_value: Mapped[int] = mapped_column(Integer, default=0)
