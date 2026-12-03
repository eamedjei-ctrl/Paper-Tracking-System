# Paper Tracker — backend

Package tracking for an office's paperwork. This is the API (FastAPI + PostgreSQL).

**Status: Phase 6 of 8** — background jobs, email + SMS notifications, reminders, manager dashboard.

- Phase 1 ✅ project setup, config, database connection, health check
- Phase 2 ✅ signup (organization + owner, 14-day trial date), login, JWT access tokens,
  rotating refresh tokens, logout, forgot/reset password, roles (owner > admin > staff > viewer),
  user management, invitations, rate limiting, **tenant isolation** (one organization can never see another's data)
- Phase 3 ✅ departments, documents, tracking numbers (e.g. `KIDO-2026-0042`), status rules,
  search / filters / sorting, overdue documents, confidential documents, audit log (written, not yet readable)
- Phase 4 ✅ transfers (send → acknowledge / reject / cancel), movement history with times, in-app
  notifications, full audit log (with IP address and browser) readable by admins
- Phase 5 ✅ attachments (PDF/JPG/PNG/DOCX checked by content, local or S3/R2 storage, signed 5-minute
  download links), QR codes + printable labels (PNG and PDF, batch sheets), public tracking page,
  advanced search (full-text incl. remarks, multi-value filters), users directory,
  refresh token in an HttpOnly cookie (website) with CSRF protection
- Phase 6 ✅ background worker (ARQ + Redis), emails (console / Resend / SMTP, HTML + text templates),
  SMS (console / Arkesel / Hubtel), per-user notification preferences, daily overdue and
  "please confirm" reminders, weekly summary, monthly usage counters, manager dashboard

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
| 15 | Archive/delete with a pending transfer | Refused (409): cancel the pending transfer first | Otherwise the recipient could acknowledge a document that no longer exists or is closed |
| 16 | Search "remarks" | Transfer remarks + status-change remarks | Both are remarks people type about a document |
| 17 | Full-text search | PostgreSQL `simple` dictionary (no English word-stemming) + a "contains" match | Works for names, local words and tracking numbers; part of a word still matches |
| 18 | Public tracking timeline | Status changes only (date + status), from the audit log | Never names or remarks |
| 19 | Labels for confidential documents | Show "Confidential" instead of the title | A label is readable by anyone who sees the paper |
| 20 | Download links | `GET /attachments/{id}/download` returns `{url, expires_in}`; open the url | Same for local and S3/R2; the link expires after 5 minutes |
| 21 | Background jobs | ARQ (not Celery) | Small, only needs Redis, which we already have |
| 22 | Scheduled times per organization | The worker wakes every hour and acts for each organization where it is 08:00 locally | Organizations can be in different timezones |
| 23 | SMS for organizations | Off by default (`sms_enabled`) | SMS costs money; an admin turns it on |
| 24 | Usage period | Calendar month in UTC (`2026-12`) | Simple and the same for every organization |
| 25 | Dashboard for staff/viewers | Only documents currently in their department, and confidential rules still apply | Managers see everything |
| 26 | Notification `type` values | Now the event names (`document_sent`, `transfer_acknowledged`, ...) | Phase 4 used `transfer_received` for "document sent" |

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
  core/filetypes.py       recognise PDF/JPG/PNG/DOCX by their first bytes ("magic bytes")
  core/auth_cookies.py    refresh-token cookie + CSRF double-submit check
  core/cache.py           60-second Redis cache for dashboard numbers
  integrations/email.py   email backends (console / resend / smtp / memory) + rendering templates
  integrations/sms.py     SMS backends (console / arkesel / hubtel / memory) + Ghana phone numbers
  templates/email/        HTML + plain-text email templates (one pair per email)
  workers/queue.py        enqueue(): hand slow work to the worker (explains queues in plain words)
  workers/jobs.py         the jobs themselves (send_email, send_sms)
  workers/worker.py       the ARQ worker: retries (3 tries, growing waits) + hourly/nightly schedule
  workers/scheduled.py    overdue / unacknowledged reminders, weekly summary, usage period
  workers/cli.py          run any scheduled task by hand
  integrations/storage.py LocalStorage / S3Storage (why files aren't in the database is explained there)
  api/v1/routers/         HTTP endpoints: health, auth, organization, users, invitations,
                          departments, documents, movements, notifications, audit_logs,
                          attachments, qr, public (tracking without login), dashboard
  schemas/                request/response shapes (what JSON goes in and out)
  services/               business rules (e.g. "can't remove the last owner")
    tracking.py           tracking numbers + how duplicates are prevented (row lock)
    status.py             the ONE dictionary of allowed status changes
    audit.py              log_action(): writes "who did what" rows (list of all actions inside)
    movement.py           transfer / acknowledge / reject / cancel, history + time calculations
    notifications.py      notify(user, event, data): in-app + email + SMS according to preferences
    preferences.py        GET/PATCH /users/me/notification-preferences
    dashboard.py          manager dashboard (all counting done in SQL)
    usage.py              monthly usage counters (SMS, documents, storage)
    attachment.py         upload / list / download link / delete rules
    qr.py                 QR codes, sticker image, label PDFs
    department.py, document.py   the rules for each
  repositories/           all database queries; base.py = TenantRepository (always filters by organization)
    document.py           visible_query(): WHO MAY SEE WHICH DOCUMENT (the only place these rules live)
  models/                 database tables, one file each: organization, user, refresh_token,
                          password_reset_token, invitation, department, document,
                          tracking_counter, audit_log (read-only guard), movement, notification, attachment,
                          notification_preference, usage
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

## How to test in /docs (Phase 5 walkthrough)

Log in as the owner and **Authorize**. Create a document first (`POST /documents`) and copy its `id`
and `tracking_number`.

1. **Attach a file** — `POST /api/v1/documents/{document_id}/attachments` → **Try it out** → choose a
   PDF, JPG, PNG or Word (.docx) file → **Execute** (201). Max 10 MB.
   Try renaming a program (e.g. `something.exe`) to `.pdf` and uploading it: **400 file_type_not_allowed**,
   because the file's contents are checked, not its name.
2. **List / download** — `GET /documents/{id}/attachments`, then `GET /attachments/{attachment_id}/download`
   → `{"url": ..., "expires_in": 300}`. Paste the url into a new browser tab: the file downloads.
   After 5 minutes the same url gives 404. `DELETE /attachments/{id}` removes it (uploader or admin).
3. **QR code** — `GET /documents/{id}/qr` shows the QR image right in /docs. Add `label=true` for a
   sticker (QR + tracking number + organization + title). Scan it with your phone camera (see below).
4. **Label PDF** — `GET /documents/{id}/qr/label.pdf` (one label), or `POST /documents/qr/batch` with
   `{"document_ids": ["<id1>", "<id2>"]}` → one A4 sheet, 12 labels per page. Click **Download file**.
5. **Public tracking (no login)** — click **Authorize** → **Logout** (or use a private window), then
   `GET /api/v1/public/track/{tracking_number}`: status, organization, current department and a timeline
   of status changes. No staff names, no remarks. A confidential document shows only number, status and
   last update. Organizations can switch this off: `PATCH /organization {"public_tracking_enabled": false}`.
   Max 20 lookups per minute per IP.
6. **Advanced search** — `GET /api/v1/documents` with e.g. `q=signature` (also finds remarks),
   `status=received&status=in_review` (repeat a filter for "any of"), `has_attachments=true`,
   `pending_transfer=true`, `held_by_me=true`, `my_department=true`, `created_by=<user id>`,
   `is_confidential=false`, `due_from=2026-12-01&due_to=2026-12-31`.
7. **Users directory** — `GET /api/v1/users/directory?q=ama` works for every role (staff and viewers
   too): only active users, with name, role and department. No emails or phone numbers. Use it to
   pick a transfer recipient.

### Scanning QR codes with your phone (development)

The QR code contains `PUBLIC_APP_URL/track/<number>`. On a phone, `localhost` means the phone itself,
so use your Mac's Wi-Fi address instead:

1. Find it: `ipconfig getifaddr en0` (e.g. `192.168.1.20`).
2. In `backend/.env`: `PUBLIC_APP_URL=http://192.168.1.20:3000` and add it to CORS:
   `CORS_ORIGINS=http://localhost:3000,http://192.168.1.20:3000`. Restart the backend.
3. Start the frontend so the phone can reach it: `npm run dev -- --host`.
4. Phone and Mac on the same Wi-Fi. Scan → the public tracking page opens.
   (If it doesn't load, allow incoming connections in the macOS firewall.)

### Files: local folder or S3 / Cloudflare R2

`STORAGE_BACKEND=local` (default) saves files in `backend/uploads/` (ignored by git). For production set
`STORAGE_BACKEND=s3` plus `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`
(see `.env.example`). Only the file's details live in the database; `app/integrations/storage.py` explains why.

## For the frontend developer: login cookies (refresh token)

- `POST /auth/login`, `/auth/signup`, `/invitations/accept` and `/auth/refresh` return the tokens in the
  JSON body **and** set two cookies:
  - `pt_refresh`: the refresh token. **HttpOnly** (JavaScript can't read it), `SameSite=Lax`,
    `Path=/api/v1/auth`, lasts 7 days, `Secure` in production.
  - `pt_csrf`: a random value JavaScript CAN read (also sent in the `X-CSRF-Token` response header).
- Keep the **access token in memory only** (not localStorage). When it expires (15 min) or on page load:
  `fetch("/api/v1/auth/refresh", {method: "POST", credentials: "include", headers: {"X-CSRF-Token": <pt_csrf value>}})`
  with **no body** → new access token; both cookies are replaced (the refresh token rotates).
- Logout: `POST /api/v1/auth/logout` the same way (credentials + `X-CSRF-Token`) → cookies cleared.
- Missing or wrong `X-CSRF-Token` with cookie-based refresh/logout → **403 csrf_failed**. This stops other
  websites from using your browser's cookies ("CSRF").
- Every request must use `credentials: "include"` (axios: `withCredentials: true`) for cookies to be sent.
  CORS only allows the origins listed in `CORS_ORIGINS` (never `*`).
- Apps without cookies can still send `{"refresh_token": "..."}` in the body, exactly as before.
- Settings: `REFRESH_COOKIE_NAME`, `CSRF_COOKIE_NAME`, `COOKIE_SECURE` (see `.env.example`).

## Background worker, emails and SMS (Phase 6)

**Why a worker?** Sending an email or SMS means waiting for another company's server, and sometimes
trying again. The API only puts a small note on a queue in Redis ("email Ama about KIDO-2026-0042")
and answers straight away; the **worker** picks notes off the queue and does the slow part, retrying
3 times (waiting 30 s, then 60 s) if a provider fails. A failed email can never undo your transfer.
The worker also runs the scheduled reminders. Details: `app/workers/queue.py` and `worker.py`.

Start everything (three terminals, from `backend/`):

```bash
redis-server                                        # or: brew services start redis
.venv/bin/uvicorn app.main:app --reload             # the API
.venv/bin/arq app.workers.worker.WorkerSettings     # the worker: emails/SMS appear HERE (console backends)
```

With Docker: `docker compose up --build` starts api, worker, postgres and redis together.
No worker running? Set `JOBS_MODE=inline` in `.env` and emails/SMS are sent inside the request instead.

Development never sends real messages: `EMAIL_BACKEND=console` and `SMS_BACKEND=console` print them.
Production: `EMAIL_BACKEND=resend` + `RESEND_API_KEY` (or `smtp` + `SMTP_*`), `SMS_BACKEND=arkesel` +
`ARKESEL_API_KEY` (or `hubtel` + `HUBTEL_CLIENT_ID/SECRET`). All settings are in `.env.example`.

**Who gets what.** `notify(user, event, data)` in `app/services/notifications.py` sends to every channel
the user has on. Defaults: in-app + email for everything; SMS only for "document sent to you" and
"overdue". SMS also needs the organization to allow it (`PATCH /organization {"sms_enabled": true}`)
and a valid Ghana number (`0241234567` is stored as `233241234567`). Invitation and password-reset
links are now emailed (in development you see them in the worker's terminal; outside production the
API still returns `invite_url` too).

**Scheduled tasks** (times in each organization's timezone, default Africa/Accra):

| When | What |
|---|---|
| daily 08:00 | overdue reminder to the holder; more than 3 days overdue also to the department head + admins/owners; never twice the same day |
| daily 08:00 | "please confirm receipt" to recipients of transfers waiting more than 24 hours |
| Monday 08:00 | weekly summary to admins and owners |
| daily 00:05 UTC | makes sure this month's usage row exists (new period on the 1st) |

Run any of them now: `python -m app.workers.cli overdue` (also `unacknowledged`, `weekly-summary`,
`usage`; add `--inline` to send right there without a worker).

## How to test in /docs (Phase 6 walkthrough)

Start the API **and** the worker (above), keep the worker's terminal visible.

1. As the owner: `PATCH /api/v1/organization` `{"sms_enabled": true}`.
2. Invite a staff member and accept the invitation (the invitation email appears in the worker terminal).
   Log in as them and `PATCH /api/v1/users/me/notification-preferences` with `{"phone": "0241234567"}`.
   `GET` the same URL shows every event with its in-app / email / SMS switches.
3. As the owner, create a document with a due date in the past, e.g. `"due_date": "2026-11-20"`,
   and `POST /documents/{id}/transfer` it to the staff member.
4. Look at the worker terminal: an **EMAIL** "…was sent to you" and an **SMS**
   "Paper Tracker: KIDO-2026-0001 'Leave Request' was sent to you by K. Mensah. Please confirm receipt."
5. Run the overdue task by hand: `.venv/bin/python -m app.workers.cli overdue` → it prints how many
   documents/notifications; the reminder emails appear in the worker terminal. Run it again: 0 (once a day).
6. Dashboard, in /docs under **dashboard**: `GET /dashboard/summary`, `/by-department`,
   `/trends?period=30d`, `/bottlenecks`, `/my`, `/recent-activity` (admins only). Log in as a staff
   member to see the department-only version.

## Database migrations

```bash
alembic revision --autogenerate -m "describe the change"   # after editing models
alembic upgrade head                                        # apply to the database
```
