"""Plan limits. Mirrors frontend/src/lib/plans.ts, but THIS copy is the one that is enforced."""
from dataclasses import dataclass

from sqlalchemy.orm import Session

from .config import get_settings
from .models import Subscription

GB = 1024**3
MAX_PDF_BYTES = 50 * 1024 * 1024


@dataclass(frozen=True)
class Entitlements:
    max_papers: int | None
    storage_bytes: int
    bulk_import: bool
    saved_searches: bool
    max_collections: int | None
    custom_reminders: bool
    shared_projects: bool


def _plans() -> dict[str, Entitlements]:
    return {
        "standard": Entitlements(200, 1 * GB, False, False, 10, False, False),
        "premium": Entitlements(None, int(get_settings().premium_storage_gb * GB), True, True, None, True, True),
    }


def effective_plan(plan: str, status: str) -> str:
    """Paid access only while active/trialing (past_due keeps a grace period)."""
    return "premium" if plan == "premium" and status in ("active", "trialing", "past_due") else "standard"


def get_entitlements(db: Session, user_id: str) -> tuple[str, str, Entitlements]:
    sub = db.get(Subscription, user_id)
    plan, status = (sub.plan, sub.status) if sub else ("standard", "none")
    return plan, status, _plans()[effective_plan(plan, status)]
