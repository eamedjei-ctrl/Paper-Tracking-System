"""DELETE /api/account — permanently delete the signed-in user and everything they own."""
import stripe
from fastapi import APIRouter, Depends

from ..config import get_settings
from ..deps import Caller, require_user
from ..models import Subscription
from ..storage import delete_user_files

router = APIRouter()


@router.delete("/account")
def delete_account(c: Caller = Depends(require_user)):
    # 1. Cancel any subscription
    sub = c.db.get(Subscription, c.id)
    s = get_settings()
    if sub and sub.stripe_subscription_id and s.stripe_configured:
        try:
            stripe.api_key = s.stripe_secret_key
            stripe.Subscription.cancel(sub.stripe_subscription_id)
        except Exception:
            pass
    # 2. Delete the user — the database cascades this to every row they own
    c.db.delete(c.user)
    c.db.commit()
    # 3. Remove their PDFs
    delete_user_files(c.id)
    return {"ok": True}
