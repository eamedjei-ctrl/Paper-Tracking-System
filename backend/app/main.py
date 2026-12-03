"""The entry point. Start the server with:

    uvicorn app.main:app --reload

then open http://localhost:8000/docs
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.routers import (
    attachments,
    audit_logs,
    auth,
    dashboard,
    departments,
    documents,
    health,
    invitations,
    movements,
    notifications,
    organization,
    public,
    qr,
    users,
)
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import RequestIDMiddleware, setup_logging
from app.core.rate_limit import register_rate_limiting

settings = get_settings()
setup_logging(settings.debug)

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Track physical and digital documents as they move between staff and departments.",
)

# Middleware runs on every request, outermost first.
app.add_middleware(RequestIDMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,  # only our frontend may call the API from a browser
    allow_credentials=True,
    allow_methods=["*"],
    # Explicit list (with credentials, browsers want specific headers). X-CSRF-Token: see auth_cookies.py
    allow_headers=["Authorization", "Content-Type", "X-CSRF-Token", "X-Request-ID"],
    expose_headers=["X-Request-ID", "X-CSRF-Token", "Content-Disposition"],
)

register_exception_handlers(app)
register_rate_limiting(app)

# Every endpoint lives under /api/v1. A future /api/v2 can sit beside it without breaking old apps.
API_V1 = "/api/v1"
app.include_router(health.router, prefix=API_V1)
app.include_router(auth.router, prefix=API_V1)
app.include_router(organization.router, prefix=API_V1)
app.include_router(users.router, prefix=API_V1)
app.include_router(invitations.router, prefix=API_V1)
app.include_router(departments.router, prefix=API_V1)
app.include_router(qr.router, prefix=API_V1)
app.include_router(documents.router, prefix=API_V1)
app.include_router(movements.router, prefix=API_V1)
app.include_router(notifications.router, prefix=API_V1)
app.include_router(audit_logs.router, prefix=API_V1)
app.include_router(attachments.router, prefix=API_V1)
app.include_router(public.router, prefix=API_V1)
app.include_router(dashboard.router, prefix=API_V1)
