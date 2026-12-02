# Paper Tracker — backend

Package tracking for an office's paperwork. This is the API (FastAPI + PostgreSQL).

**Status: Phase 4 of 8** — transfers, acknowledgement, movement history, audit log.

- Phase 1 ✅ project setup, config, database connection, health check
- Phase 2 ✅ signup (organization + owner, 14-day trial date), login, JWT access tokens,
  rotating refresh tokens, logout, forgot/reset password, roles (owner > admin > staff > viewer),
  user management, invitations, rate limiting, **tenant isolation** (one organization can never see another's data)
- Phase 3 ✅ departments, documents, tracking numbers (e.g. `KIDO-2026-0042`), status rules,
  search / filters / sorting, overdue documents, confidential documents, audit log (written, not yet readable)
- Phase 4 ✅ transfers (send → acknowledge / reject / cancel), movement history with times, in-app
  notifications, full audit log (with IP address and browser) readable by admins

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
| 11 | New due date sent with a transfer | Stored on the movement; applied when the recipient **acknowledges** | If the transfer is rejected or cancelled, the old due date stays |
| 12 | Who sees a document's audit trail (`/documents/{id}/audit`) | Anyone who may see the document | Same rules as the document itself (confidential stays hidden). The whole-organization log is admins only |
| 13 | Failed logins in the audit log | Recorded only for emails that belong to an account | An unknown email belongs to no organization |
| 14 | Pending recipient | May see the document while the transfer waits, even if confidential | They need to check what they're receiving; access ends if they reject it |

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
  core/request_context.py the caller's IP address + browser for the current request (used by the audit log)
  api/v1/routers/         HTTP endpoints: health, auth, organization, users, invitations,
                          departments, documents, movements, notifications, audit_logs
  schemas/                request/response shapes (what JSON goes in and out)
  services/               business rules (e.g. "can't remove the last owner")
    tracking.py           tracking numbers + how duplicates are prevented (row lock)
    status.py             the ONE dictionary of allowed status changes
    audit.py              log_action(): writes "who did what" rows (list of all actions inside)
    movement.py           transfer / acknowledge / reject / cancel, history + time calculations
    notifications.py      notify() + channels (in-app today; email/SMS plug in here in Phase 6)
    department.py, document.py   the rules for each
  repositories/           all database queries; base.py = TenantRepository (always filters by organization)
    document.py           visible_query(): WHO MAY SEE WHICH DOCUMENT (the only place these rules live)
  models/                 database tables, one file each: organization, user, refresh_token,
                          password_reset_token, invitation, department, document,
                          tracking_counter, audit_log (read-only guard), movement, notification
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

## How to test in /docs (Phase 4 walkthrough: two users)

You need two people in the same organization. Tip: open /docs in two browser windows
(one normal, one private) so each can stay **Authorized** as a different person.

1. **User A** = the owner from the Phase 2 walkthrough. Invite **User B** (`POST /invitations`,
   role `staff`) and accept it (`POST /invitations/accept`). Note B's id from `GET /users`.
2. **A creates a document** — `POST /api/v1/documents` `{"title": "Contract for signing"}`.
   Copy its `id` and `tracking_number`.
3. **A transfers it to B** — `POST /api/v1/documents/{document_id}/transfer`:
   ```json
   {"to_user_id": "<B's id>", "remarks": "Please sign and pass on", "due_date": "2026-12-20"}
   ```
   You get a movement with `"status": "pending"`. Copy its `id`.
   `GET /documents/{id}` still shows **A** as `current_holder_id` (the holder changes only when B confirms),
   and `pending_movement_id` is set. Trying to transfer again now gives 409.
4. **Log in as B** (`POST /auth/login`) and **Authorize** with B's token.
5. **B checks what's waiting** — `GET /api/v1/movements/pending` → the transfer is there.
   `GET /api/v1/notifications` → "<A> sent you Contract for signing (KIDO-2026-0001)";
   `GET /api/v1/notifications/unread-count` → `{"unread": 1}`.
6. **B acknowledges** — `POST /api/v1/movements/{movement_id}/acknowledge` → `"status": "acknowledged"`.
   (Or try `POST /movements/{id}/reject` with `{"reason": "Not for me"}`: A stays the holder.)
7. **The document shows B as holder** — `GET /api/v1/documents/{document_id}`: `current_holder_id` = B,
   `due_date` = 2026-12-20, and a `movements` list with the hand-over.
8. **Movement history** — `GET /api/v1/documents/{document_id}/movements`: names of both people and
   departments, `time_to_acknowledge` (sent → confirmed) and `time_held` (how long B has held it).
9. **Audit log** — as A (owner): `GET /api/v1/audit-logs` (filter with `action=movement.acknowledged`,
   `user_id`, `entity_type`, `date_from`…), or `GET /api/v1/documents/{document_id}/audit` for just
   this document: created → transferred → acknowledged, each with who, when, IP address and browser.
   There is no way to edit or delete an entry (DELETE returns 405).

Other endpoints: `POST /movements/{id}/cancel` (sender or admin, only while pending),
`GET /movements/sent` (your transfers still waiting), `PATCH /notifications/{id}/read`, `POST /notifications/read-all`.

### Transfers are "all or nothing"

A transfer changes three things: it adds the movement, marks the document as "pending", and writes
the audit entry. These happen inside ONE database transaction: they are saved together by a single
`commit()` at the end, and if anything fails before that, `rollback()` throws all of them away. So you
can never end up with a movement but no audit entry, or a document stuck "pending" with no movement.
Acknowledge, reject and cancel work the same way. Notifications are sent only after the commit, so
nobody is told about a transfer that didn't happen. (`app/services/movement.py` explains this in code;
`test_transfer_rolls_back_completely_if_something_fails` proves it.)

### Audit log is read-only

Entries are written by `log_action()` in the same transaction as the change they describe. The API has
only GET endpoints for them, and `app/models/audit_log.py` makes SQLAlchemy refuse to update or delete
an entry, so even a programming mistake can't rewrite history.

## Database migrations

```bash
alembic revision --autogenerate -m "describe the change"   # after editing models
alembic upgrade head                                        # apply to the database
```
