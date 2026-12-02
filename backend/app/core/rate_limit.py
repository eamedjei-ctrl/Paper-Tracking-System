"""Rate limiting with slowapi: "at most N requests per minute from one IP address".

Used on login, signup and forgot-password so bots can't guess passwords or spam signups.
Limits come from settings (RATE_LIMIT_LOGIN etc.) and can be switched off with
RATE_LIMIT_ENABLED=false (the tests do that).

Usage on an endpoint (the endpoint must take a `request: Request` argument):

    @router.post("/login")
    @limiter.limit(lambda: get_settings().rate_limit_login)
    def login(request: Request, ...): ...
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.core.config import get_settings

limiter = Limiter(key_func=get_remote_address, enabled=get_settings().rate_limit_enabled)


def register_rate_limiting(app: FastAPI) -> None:
    app.state.limiter = limiter

    @app.exception_handler(RateLimitExceeded)
    async def too_many(_: Request, exc: RateLimitExceeded) -> JSONResponse:
        # Same error shape as everything else (see app/core/exceptions.py).
        body = {
            "error": {
                "code": "rate_limited",
                "message": "Too many attempts. Please wait a minute and try again.",
                "details": None,
            }
        }
        return JSONResponse(body, status_code=429)
