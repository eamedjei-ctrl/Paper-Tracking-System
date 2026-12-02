# Paper Tracker — backend

Package tracking for an office's paperwork. This is the API (FastAPI + PostgreSQL).

**Status: Phase 1 of 8** — project setup, config, database connection, health check.

## Agreed decisions (amendments to the original spec)

| # | Spec said | We do instead | Why |
|---|---|---|---|
| 1 | Email unique per organization | Email unique across the whole platform | Otherwise login can't tell which organization you mean |
| 2 | `passlib[bcrypt]` | `bcrypt` directly | passlib is unmaintained and breaks with current bcrypt |
| 3 | Python 3.12 | 3.12 in Docker, 3.13 on the Mac | 3.12 isn't installed locally; the code works on both |
| 4 | Async SQLAlchemy | Normal (sync) SQLAlchemy 2.0 | Easier to read and debug while learning; FastAPI runs it in worker threads |
| 5 | Trial ends | Organization drops to the Free plan | Nobody is locked out of their own records |
| 6 | Paystack renews monthly | Cards renew automatically; mobile money gets a "pay now" reminder before renewal, then the 7-day grace period | Paystack can't auto-charge mobile money |
| 7 | Confidential: "department head" | Head of the document's **current** department | The spec didn't say which department |

## Folder map

```
app/
  main.py                 starts the app: middleware, error handling, routers
  core/config.py          all settings, read from .env
  core/exceptions.py      one error format: {"error": {"code", "message", "details"}}
  core/logging.py         JSON logs + a request ID on every request
  db/base.py              shared columns: UUID id, created_at, updated_at, deleted_at
  db/session.py           database connection; get_db() for endpoints
  api/v1/routers/health.py   GET /api/v1/health
  models/ schemas/ repositories/ services/ workers/ integrations/   (filled in later phases)
alembic/                  database migrations
tests/                    pytest
```

## Run it — option A: on your Mac, no Docker (SQLite)

```bash
cd "paper-tracker/backend"
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs

## Run it — option B: Docker (PostgreSQL + Redis, like production)

Install Docker Desktop first, then:

```bash
cd "paper-tracker/backend"
cp .env.example .env
docker compose up --build
```

Stop with `Ctrl+C`; `docker compose down` removes the containers (your data stays in the `pgdata` volume).

## Test it

```bash
pytest          # runs the tests
ruff check .    # checks code style
```

In the browser: open http://localhost:8000/docs → **GET /api/v1/health** → **Try it out** → **Execute**.
You should get `{"status": "ok", "database": "ok", "redis": "not_configured"}`
(with Docker, `"redis": "ok"`).

## Database migrations (you'll use these from Phase 2)

```bash
alembic revision --autogenerate -m "describe the change"   # after editing models
alembic upgrade head                                        # apply to the database
```
