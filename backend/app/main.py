"""PaperTrail API.

Run:   uvicorn app.main:app --reload --port 8000
Docs:  http://localhost:8000/docs   (try every endpoint in the browser)
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import errors, models  # noqa: F401  (importing models registers the tables)
from .config import get_settings
from .database import Base, engine
from .routers import account, admin, auth, billing, doi, ops, papers, upload, workspace


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)  # creates any missing tables (use Alembic once you have real data)
    get_settings().upload_dir.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(title="PaperTrail API", version="1.0.0", lifespan=lifespan)
errors.install(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().allowed_origins,
    allow_methods=["*"],
    allow_headers=["authorization", "content-type"],
)

for r in (auth, workspace, ops, papers, upload, doi, account, billing, admin):
    app.include_router(r.router, prefix="/api")


@app.get("/health")
def health():
    return {"ok": True, "database": engine.dialect.name, "stripe": get_settings().stripe_configured}
