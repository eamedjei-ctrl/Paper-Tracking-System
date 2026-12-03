"""A tiny Redis cache for slow dashboard numbers: remember a result for 60 seconds.

If Redis isn't configured or is down, we simply compute the result every time (no error).
"""

import json
import logging
from collections.abc import Callable

from app.core.config import get_settings

log = logging.getLogger("app.cache")
_client = None


def _redis():
    global _client
    url = get_settings().redis_url
    if not url:
        return None
    if _client is None:
        import redis

        _client = redis.Redis.from_url(url, socket_connect_timeout=1, socket_timeout=1)
    return _client


def cached(key: str, compute: Callable[[], dict | list], seconds: int | None = None) -> dict | list:
    """Return the cached JSON value for `key`, or compute it, store it, and return it."""
    seconds = seconds if seconds is not None else get_settings().dashboard_cache_seconds
    client = _redis()
    if client is not None and seconds > 0:
        try:
            hit = client.get(key)
            if hit is not None:
                return json.loads(hit)
        except Exception:
            log.warning("cache unavailable", exc_info=True)
            client = None
    value = compute()
    if client is not None and seconds > 0:
        try:
            client.setex(key, seconds, json.dumps(value, default=str))
        except Exception:
            log.warning("cache unavailable", exc_info=True)
    return value
