"""Putting work on the queue.

WHAT IS A QUEUE AND A WORKER? (plain words)
Sending an email or SMS means talking to another company's server over the internet. That can
take seconds, or fail and need another try. We don't want the person who clicked "Transfer" to
wait for that. So the request only writes a small note ("send this email to Ama") into a list
kept in Redis: the QUEUE. A separate program, the WORKER (app/workers/worker.py), reads notes
from the queue one by one and does the slow work. If it fails, the worker tries again later
(3 tries, waiting longer each time). The request finished long ago, so the user never waits
and a failing email can never undo their transfer.

enqueue("send_email", template=..., context=...) is all the rest of the app needs to call.
JOBS_MODE=inline runs the job immediately instead (tests). If Redis can't be reached, we also
run it immediately (and log a warning), so nothing is silently lost.
"""

import asyncio
import logging

from app.core.config import get_settings

log = logging.getLogger("app.queue")


def _redis_settings():
    from arq.connections import RedisSettings

    return RedisSettings.from_dsn(get_settings().redis_url)


async def _enqueue(name: str, kwargs: dict) -> None:
    from arq import create_pool

    pool = await create_pool(_redis_settings())
    try:
        await pool.enqueue_job(name, **kwargs)
    finally:
        await pool.aclose()


def run_now(name: str, kwargs: dict) -> None:
    """Run a job immediately. Errors are logged, never raised to the caller."""
    from app.workers.jobs import JOBS

    try:
        JOBS[name](**kwargs)
    except Exception:
        log.exception("background job failed", extra={"extra_fields": {"job": name}})


def enqueue(name: str, **kwargs) -> None:
    s = get_settings()
    if s.jobs_mode == "queue" and s.redis_url:
        try:
            asyncio.run(_enqueue(name, kwargs))
            return
        except Exception:
            log.warning("could not reach the job queue; running the job now", exc_info=True)
    run_now(name, kwargs)
