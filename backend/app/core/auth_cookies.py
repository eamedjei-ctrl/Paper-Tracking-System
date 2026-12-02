"""Refresh tokens in cookies, for the website.

WHY A COOKIE: JavaScript can read anything in localStorage, so a malicious script (XSS) could
steal a refresh token kept there. An HttpOnly cookie can't be read by JavaScript at all; the
browser just sends it along automatically. The short-lived ACCESS token is still returned in
the JSON body and kept in memory by the frontend.

The refresh cookie:  HttpOnly, SameSite=Lax, Path=/api/v1/auth (only sent to the auth endpoints),
                     Max-Age = refresh token lifetime, Secure in production (https only).

WHY CSRF PROTECTION: because the browser sends cookies automatically, another website could try
to make your browser call /auth/refresh or /auth/logout ("cross-site request forgery").
We use the "double-submit" defence:
  - next to the refresh cookie we set a second, READABLE cookie with a random CSRF value;
  - when the refresh token comes from the cookie, the request must ALSO send that value in the
    X-CSRF-Token header. Our frontend can read the cookie and copy it into the header; another
    website can't read our cookies, so it can't produce the header -> 403.
Apps that send the refresh token in the JSON body (old way, mobile apps) don't need CSRF:
a forged request can't know the token.
"""

import secrets

from fastapi import Request, Response

from app.core.config import get_settings
from app.core.exceptions import Forbidden, Unauthorized

AUTH_COOKIE_PATH = "/api/v1/auth"
CSRF_HEADER = "X-CSRF-Token"


def set_auth_cookies(response: Response, refresh_token: str) -> None:
    s = get_settings()
    max_age = s.refresh_token_days * 24 * 3600
    response.set_cookie(
        s.refresh_cookie_name,
        refresh_token,
        max_age=max_age,
        path=AUTH_COOKIE_PATH,
        httponly=True,
        secure=s.cookies_secure,
        samesite="lax",
    )
    csrf = secrets.token_urlsafe(32)
    response.set_cookie(
        s.csrf_cookie_name,
        csrf,
        max_age=max_age,
        path="/",  # readable by the frontend's JavaScript on every page
        httponly=False,
        secure=s.cookies_secure,
        samesite="lax",
    )
    # Also in a header, for a frontend on a different domain that can't read our cookies.
    response.headers[CSRF_HEADER] = csrf


def clear_auth_cookies(response: Response) -> None:
    s = get_settings()
    response.delete_cookie(s.refresh_cookie_name, path=AUTH_COOKIE_PATH, secure=s.cookies_secure, httponly=True)
    response.delete_cookie(s.csrf_cookie_name, path="/", secure=s.cookies_secure)


def refresh_token_from(request: Request, body_token: str | None) -> str:
    """The refresh token from the JSON body (no CSRF check needed) or else from the cookie
    (then the X-CSRF-Token header must match the CSRF cookie)."""
    if body_token:
        return body_token
    s = get_settings()
    cookie_token = request.cookies.get(s.refresh_cookie_name)
    if not cookie_token:
        raise Unauthorized("Please log in again (no refresh token)", code="invalid_refresh_token")
    expected = request.cookies.get(s.csrf_cookie_name) or ""
    sent = request.headers.get(CSRF_HEADER) or ""
    if not expected or not secrets.compare_digest(expected, sent):
        raise Forbidden("Missing or wrong X-CSRF-Token header", code="csrf_failed")
    return cookie_token
