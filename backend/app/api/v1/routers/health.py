"""GET /api/v1/health: is the system up?

Hosting platforms (Render, Railway) and uptime monitors call this every few seconds.
It returns 200 when everything needed is working, 503 when something isn't.
"""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.db.session import database_is_up

router = APIRouter(tags=["health"])


def redis_status() -> str:
    """'ok', 'down', or 'not_configured' (Redis isn't needed until Phase 6)."""
    url = get_settings().redis_url
    if not url:
        return "not_configured"
    try:
        import redis

        redis.Redis.from_url(url, socket_connect_timeout=2).ping()
        return "ok"
    except Exception:
        return "down"


@router.get("/health")
def health() -> JSONResponse:
    db = "ok" if database_is_up() else "down"
    rd = redis_status()
    healthy = db == "ok" and rd != "down"
    return JSONResponse(
        {"status": "ok" if healthy else "degraded", "database": db, "redis": rd},
        status_code=200 if healthy else 503,
    )
