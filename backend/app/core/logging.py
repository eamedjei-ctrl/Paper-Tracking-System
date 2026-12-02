"""Structured logging with request IDs.

Every request gets an ID (or keeps the X-Request-ID it arrived with). The ID is
added to every log line and sent back in the response header, so when a user reports
a problem you can find exactly their request in the logs.
"""

import json
import logging
import time
import uuid
from contextvars import ContextVar

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.core.request_context import RequestInfo, reset_request_info, set_request_info

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")


class JsonFormatter(logging.Formatter):
    """One JSON object per line: easy for log tools to search."""

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id_var.get(),
        }
        entry.update(getattr(record, "extra_fields", {}))
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry)


def setup_logging(debug: bool = False) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.DEBUG if debug else logging.INFO)


class RequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
        token = request_id_var.set(rid)
        # Remember who is calling, for the audit log. We use the direct connection address.
        # (Behind a proxy/load balancer in production this would be the proxy's address; then
        # uvicorn's --proxy-headers option makes it the real client address again.)
        info_token = set_request_info(
            RequestInfo(
                ip_address=request.client.host if request.client else None,
                user_agent=(request.headers.get("user-agent") or "")[:300] or None,
            )
        )
        start = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            request_id_var.reset(token)
            reset_request_info(info_token)
        ms = round((time.perf_counter() - start) * 1000, 1)
        logging.getLogger("app.request").info(
            "request",
            extra={
                "extra_fields": {
                    "request_id": rid,
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "ms": ms,
                }
            },
        )
        response.headers["X-Request-ID"] = rid
        return response
