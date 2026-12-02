"""Stripe: checkout, customer portal, status and the webhook that grants Premium."""
from datetime import datetime, timezone

import stripe
from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..deps import Caller, require_user
from ..errors import ApiError
from ..models import Subscription, utcnow

router = APIRouter()


def _stripe():
    s = get_settings()
    if not s.stripe_configured:
        raise ApiError(503, "Billing is not configured")
    stripe.api_key = s.stripe_secret_key
    return s


@router.get("/billing/status")
def billing_status():
    return {"configured": get_settings().stripe_configured}


@router.post("/billing/checkout")
def checkout(c: Caller = Depends(require_user)):
    s = _stripe()
    sub = c.db.get(Subscription, c.id) or Subscription(user_id=c.id)
    if not sub.stripe_customer_id:
        sub.stripe_customer_id = stripe.Customer.create(email=c.email, metadata={"user_id": c.id}).id
        c.db.add(sub)
        c.db.commit()
    session = stripe.checkout.Session.create(
        mode="subscription",
        customer=sub.stripe_customer_id,
        client_reference_id=c.id,
        line_items=[{"price": s.stripe_premium_price_id, "quantity": 1}],
        subscription_data={"metadata": {"user_id": c.id}},
        success_url=f"{s.app_url}/app/plans?checkout=success",
        cancel_url=f"{s.app_url}/app/plans?checkout=cancel",
    )
    return {"url": session.url}


@router.post("/billing/portal")
def portal(c: Caller = Depends(require_user)):
    s = _stripe()
    sub = c.db.get(Subscription, c.id)
    if not sub or not sub.stripe_customer_id:
        raise ApiError(404, "No billing account yet")
    session = stripe.billing_portal.Session.create(customer=sub.stripe_customer_id, return_url=f"{s.app_url}/app/plans")
    return {"url": session.url}


def _map_status(st: str) -> str:
    if st in ("active", "trialing"):
        return st
    if st in ("past_due", "unpaid"):
        return "past_due"
    if st in ("canceled", "incomplete_expired"):
        return "canceled"
    return "none"


@router.post("/stripe/webhook")
async def webhook(request: Request, stripe_signature: str = Header(default=""), db: Session = Depends(get_db)):
    """The ONLY place paid plans are granted: events verified with Stripe's signature."""
    s = get_settings()
    if not s.stripe_configured:
        raise ApiError(503, "Not configured")
    try:
        event = stripe.Webhook.construct_event(await request.body(), stripe_signature, s.stripe_webhook_secret)
    except Exception:
        raise ApiError(400, "Invalid signature")
    if event["type"].startswith("customer.subscription."):
        obj = event["data"]["object"]
        customer = obj["customer"] if isinstance(obj["customer"], str) else obj["customer"]["id"]
        status = "canceled" if event["type"] == "customer.subscription.deleted" else _map_status(obj["status"])
        items = (obj.get("items") or {}).get("data") or []
        period_end = items[0].get("current_period_end") if items else None
        sub = db.scalar(select(Subscription).where(Subscription.stripe_customer_id == customer))
        if sub:
            sub.plan = "standard" if status in ("canceled", "none") else "premium"
            sub.status = status
            sub.stripe_subscription_id = obj["id"]
            sub.current_period_end = datetime.fromtimestamp(period_end, timezone.utc) if period_end else None
            sub.updated_at = utcnow()
            db.commit()
    return {"received": True}
