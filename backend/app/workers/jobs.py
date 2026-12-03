"""The actual work done in the background. Plain (non-async) functions, so they can run:
- in the worker (app/workers/worker.py wraps them for ARQ, with retries), or
- right away inside a request when JOBS_MODE=inline (tests, or when Redis is down).
"""

import logging
import uuid

from app.db.session import SessionLocal
from app.integrations.email import send_email as _send_email
from app.integrations.sms import Sms, fit_sms, get_sms_backend
from app.services import usage

log = logging.getLogger("app.jobs")


def send_email(template: str, context: dict) -> None:
    _send_email(template, context)


def send_sms(organization_id: str, to: str, text: str) -> None:
    get_sms_backend().send(Sms(to=to, text=fit_sms(text)))
    # Count it only once it was really sent (Phase 7 bills / limits on this).
    with SessionLocal() as db:
        usage.bump(db, uuid.UUID(organization_id), sms_sent=1)
        db.commit()


# Name -> function. enqueue("send_email", ...) looks the job up here.
JOBS = {"send_email": send_email, "send_sms": send_sms}
