"""The background WORKER (ARQ + Redis). Start it in its own terminal:

    arq app.workers.worker.WorkerSettings

It does two things:
1. Runs queued jobs (send_email, send_sms) put there by app/workers/queue.py.
   A failing job is tried 3 times, waiting longer each time (30s, then 60s), and every
   failure is logged. After the 3rd failure it gives up and logs an error.
2. Runs scheduled tasks (app/workers/scheduled.py): every hour on the hour, and the usage
   period check every night at 00:05 UTC.

Why ARQ (not Celery): ARQ is small, uses only Redis (which we already have), and needs no extra
broker or result backend. Celery can do more, but we don't need more yet.
"""

import asyncio
import logging

from arq import Retry, cron

from app.core.logging import setup_logging
from app.db.session import SessionLocal
from app.workers import jobs, scheduled
from app.workers.queue import _redis_settings

setup_logging()
log = logging.getLogger("app.worker")

MAX_TRIES = 3
BACKOFF_SECONDS = 30


async def _run(ctx, name: str, fn, **kwargs) -> None:
    """Run a normal (blocking) function in a thread; retry with backoff on failure."""
    try:
        await asyncio.to_thread(fn, **kwargs)
    except Exception as e:
        attempt = ctx.get("job_try", 1)
        if attempt < MAX_TRIES:
            wait = BACKOFF_SECONDS * 2 ** (attempt - 1)  # 30s, 60s
            log.warning("job failed, will retry", extra={"extra_fields": {"job": name, "try": attempt, "wait": wait}})
            raise Retry(defer=wait) from e
        log.exception("job failed for good", extra={"extra_fields": {"job": name, "tries": attempt}})


async def send_email(ctx, template: str, context: dict) -> None:
    await _run(ctx, "send_email", jobs.send_email, template=template, context=context)


async def send_sms(ctx, organization_id: str, to: str, text: str) -> None:
    await _run(ctx, "send_sms", jobs.send_sms, organization_id=organization_id, to=to, text=text)


def _with_db(task):
    def run():
        with SessionLocal() as db:
            return task(db)

    return run


async def hourly_tasks(ctx) -> None:
    await _run(ctx, "hourly_tasks", _with_db(scheduled.run_hourly))


async def usage_period(ctx) -> None:
    await _run(ctx, "usage_period", _with_db(scheduled.start_usage_period))


class WorkerSettings:
    functions = [send_email, send_sms]
    cron_jobs = [
        cron(hourly_tasks, minute=0, run_at_startup=False),
        cron(usage_period, hour=0, minute=5),
    ]
    redis_settings = _redis_settings()
    max_tries = MAX_TRIES
    job_timeout = 120
