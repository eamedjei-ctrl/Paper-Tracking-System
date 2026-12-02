"""Facts about the CURRENT request (IP address, browser) that deep code may need.

Why: the audit log wants the caller's IP address and user agent, but services shouldn't have
to pass the FastAPI Request object around. The middleware in app/core/logging.py stores them
here at the start of each request; log_action() reads them.

A ContextVar is like a global variable, except each request gets its own separate value,
so two requests running at the same time never see each other's data.
"""

from contextvars import ContextVar
from dataclasses import dataclass


@dataclass(frozen=True)
class RequestInfo:
    ip_address: str | None = None
    user_agent: str | None = None


_request_info: ContextVar[RequestInfo] = ContextVar("request_info", default=RequestInfo())  # noqa: B039 (frozen = can never change)


def set_request_info(info: RequestInfo):
    return _request_info.set(info)  # returns a token, used to undo the change


def reset_request_info(token) -> None:
    _request_info.reset(token)


def current_request_info() -> RequestInfo:
    """Outside a request (tests, scripts, background jobs) this is all None."""
    return _request_info.get()
