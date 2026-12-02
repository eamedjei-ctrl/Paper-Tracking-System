# Paper Tracker — backend

Package tracking for an office's paperwork. This is the API (FastAPI + PostgreSQL).

**Status: Phase 3 of 8** — departments and documents.

- Phase 1 ✅ project setup, config, database connection, health check
- Phase 2 ✅ signup (organization + owner, 14-day trial date), login, JWT access tokens,
  rotating refresh tokens, logout, forgot/reset password, roles (owner > admin > staff > viewer),
  user management, invitations, rate limiting, **tenant isolation** (one organization can never see another's data)
- Phase 3 ✅ departments, documents, tracking numbers (e.g. `KIDO-2026-0042`), status rules,
  search / filters / sorting, overdue documents, confidential documents, audit log (written, not yet readable)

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
| 8 | Tracking-number year | The year in the organization's timezone (default Africa/Accra = UTC) | A document logged at 00:30 on 1 January counts as the new year locally |
| 9 | Status names | Lowercase in the API: `received`, `in_review`, `approved`, `rejected`, `archived` | Easy to type and compare; error messages show them nicely ("In Review") |
| 10 | Due date | A date (no time). Overdue from the day **after** the due date (UTC) | "Due 10 Dec" shouldn't be overdue on the morning of 10 Dec |

## Folder map

```
app/
  main.py                 starts the app: middleware, error handling, routers
  core/config.py          all settings, read from .env
  core/exceptions.py      one error format: {"error": {"code", "message", "details"}}
  core/logging.py         JSON logs + a request ID on every request
  db/base.py              shared columns: UUID id, created_at, updated_at, deleted_at
  db/session.py           database connection; get_db() for endpoints
  core/security.py        password hashing (bcrypt), JWT access tokens, hashed random tokens
  core/permissions.py     get_current_user, require_role("admin") (owner > admin > staff > viewer)
  core/tenancy.py         Tenant = the caller's organization (explains how isolation works)
  core/rate_limit.py      "5 tries per minute" limits on login / signup / forgot-password
  api/v1/routers/         HTTP endpoints: health, auth, organization, users, invitations,
                          departments, documents
  schemas/                request/response shapes (what JSON goes in and out)
  services/               business rules (e.g. "can't remove the last owner")
    tracking.py           tracking numbers + how duplicates are prevented (row lock)
    status.py             the ONE dictionary of allowed status changes
    audit.py              log_action(): writes "who did what" rows
    department.py, document.py   the rules for each
  repositories/           all database queries; base.py = TenantRepository (always filters by organization)
    document.py           visible_query(): WHO MAY SEE WHICH DOCUMENT (the only place these rules live)
  models/                 database tables, one file each: organization, user, refresh_token,
                          password_reset_token, invitation, department, document,
                          tracking_counter, audit_log
  workers/ integrations/  (later phases)
alembic/                  database migrations
tests/                    pytest
```

## Settings added in Phase 2 (.env)

| Variable | Default | Meaning |
|---|---|---|
| `JWT_SECRET` | dev-only value | Signs login tokens. **Required in production** (app refuses to start without it). Make one: `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `ACCESS_TOKEN_MINUTES` | 15 | Access token lifetime |
| `REFRESH_TOKEN_DAYS` | 7 | Refresh token lifetime (rotated on every use) |
| `FRONTEND_URL` | http://localhost:3000 | Used to build invitation / reset links |
| `RATE_LIMIT_ENABLED` | true | `false` turns rate limits off (tests do this) |
| `RATE_LIMIT_LOGIN` / `RATE_LIMIT_SIGNUP` / `RATE_LIMIT_FORGOT_PASSWORD` | 5/minute | Per IP address |

Other fixed values (in `app/core/config.py`): trial 14 days, invitations valid 7 days, reset links 1 hour.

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

## How to test in /docs (Phase 2 walkthrough)

Start the server (`uvicorn app.main:app --reload`) and open http://localhost:8000/docs. Keep the
terminal visible: invitation and password-reset links are printed there (no emails until Phase 6).

1. **Sign up** — `POST /api/v1/auth/signup` → **Try it out**, body:
   ```json
   {"organization_name": "Kido Ltd", "tracking_prefix": "KIDO", "full_name": "Ama Mensah",
    "email": "ama@example.com", "password": "password123"}
   ```
   → **Execute**. You get `access_token` and `refresh_token` (201).
2. **Log in** — `POST /api/v1/auth/login` with `{"email": "ama@example.com", "password": "password123"}`.
   Copy the `access_token` value (without the quotes).
3. **Authorize** — click the green **Authorize** button (padlock, top right), paste the access token,
   click **Authorize**, then **Close**. Every request now carries your login.
   (Access tokens last 15 minutes; after that log in again or use `POST /auth/refresh`.)
4. **Who am I** — `GET /api/v1/auth/me` → you, role `owner`, with your organization (see `trial_ends_at`).
5. **Invite** — `POST /api/v1/invitations` with `{"email": "kofi@example.com", "role": "staff"}`.
   The response has `invite_url`, and the server console prints a line `"message": "invitation link"`
   with the same link. Copy the part after `token=`.
6. **Accept** — `POST /api/v1/invitations/accept` (no login needed) with
   `{"token": "<paste token>", "full_name": "Kofi Boateng", "password": "password123"}`.
   Kofi now exists: check `GET /api/v1/users` (as Ama) — two users.
7. Try the rules: log in as Kofi, **Authorize** with his token, then `GET /api/v1/users` → 403
   (staff can't manage users); `PATCH /api/v1/organization` → 403.

## How to test in /docs (Phase 3 walkthrough)

Log in as an owner or admin and **Authorize** (steps 1–3 of the Phase 2 walkthrough above).
Status values are always lowercase: `received`, `in_review`, `approved`, `rejected`, `archived`.

1. **Create a department** — `POST /api/v1/departments`:
   ```json
   {"name": "Registry", "code": "REG", "location": "Main block, room 4"}
   ```
   Copy the `id` from the response. (Try the same name again, e.g. `"registry"` → 409: names are unique, ignoring case.)
2. **Create a document** — `POST /api/v1/documents`:
   ```json
   {"title": "Request for transcript", "document_type": "letter", "priority": "high",
    "due_date": "2026-12-31", "department_id": "<paste the department id>"}
   ```
   The response has `tracking_number` (e.g. `KIDO-2026-0001`), `status: "received"`, and you as
   `current_holder_id`. Create another one: it gets `...-0002`.
3. **Find it by tracking number** — `GET /api/v1/documents/by-tracking/{tracking_number}` with
   `kido-2026-0001` (lowercase works too). Also try `GET /api/v1/documents?q=transcript`,
   `?status=received`, `?sort=-priority`, `?overdue=true`.
4. **Move it through statuses** — `PATCH /api/v1/documents/{document_id}/status`, one at a time:
   ```json
   {"status": "in_review", "remarks": "Checking the student's records"}
   ```
   then `{"status": "approved"}`, then `{"status": "archived"}`. Each returns the updated document.
5. **Try an invalid change** — on the archived document send `{"status": "received"}` → **400**:
   ```json
   {"error": {"code": "invalid_status_transition",
              "message": "Cannot change status from Archived to Received", "details": {...}}}
   ```
   Editing it (`PATCH /api/v1/documents/{id}`) now gives 409: archived documents are locked.
6. **Department delete protection** — create a document in a department, then
   `DELETE /api/v1/departments/{id}` → 409 "still holds 1 active document(s)".

Allowed status changes: received → in_review → approved | rejected; rejected → in_review | archived;
approved → archived. Only the current holder or an admin/owner may change the status.

Who sees what: viewers only see documents in their own department (set it with `PATCH /users/{id}`
`{"department_id": ...}`). Confidential documents are only visible to the current holder, the creator,
the head of the document's current department, admins and owners. Everyone else gets 404.

### Tracking numbers never repeat

`app/services/tracking.py` keeps one counter row per organization and year. Creating a document locks
that row (`SELECT ... FOR UPDATE`) until the document is saved, so two people clicking "Create" at the
same moment queue up instead of reading the same number. A UNIQUE constraint on `tracking_number`
is a second safety net. `tests/test_tracking_concurrency.py` proves it with 12 threads on real
PostgreSQL (it is skipped if PostgreSQL isn't running; set `TEST_POSTGRES_URL` to point it elsewhere).

## Database migrations

```bash
alembic revision --autogenerate -m "describe the change"   # after editing models
alembic upgrade head                                        # apply to the database
```
