# PaperTrail backend (Python · FastAPI)

The API the frontend talks to. It stores everything in a database, handles accounts, and keeps uploaded PDFs.

| Piece | What it does | Where |
|---|---|---|
| **FastAPI** | Receives requests from the frontend and sends back JSON | `app/main.py`, `app/routers/` |
| **SQLAlchemy** | Talks to the database. SQLite by default, PostgreSQL when you go live | `app/database.py`, `app/models.py` |
| **Pydantic** | Checks every request body before it's used | `app/schemas.py` |
| **bcrypt + JWT** | Hashes passwords, issues login tokens | `app/security.py`, `app/routers/auth.py` |
| **Access rules** | Who may see or change what | `app/deps.py` |

## Run it

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Open **http://localhost:8000/docs** to see and try every endpoint.
The database file `papertrail.db` and the `uploads/` folder are created on first start.

Then in `frontend/.env.local` set `NEXT_PUBLIC_API_URL=http://localhost:8000` and run the frontend as usual.

## Make yourself an admin

Sign up in the app, then:

```bash
python -m app.cli make-admin you@example.com --owner
```

## Tests

```bash
pytest
```

Each run uses a fresh temporary database.

## Moving to PostgreSQL

1. Create a database, e.g. `createdb papertrail`.
2. In `backend/.env`: `DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/papertrail`
3. Restart. The tables are created automatically.

Nothing else changes: the code is the same for both databases.

## Before going live

- Set `JWT_SECRET` to a long random string: `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
- Password-reset links are currently **printed in the server log** instead of emailed. Hook up an email
  service in `request_reset` in `app/routers/auth.py`.
- Set `APP_URL` / `API_URL` to your real addresses (they control CORS and PDF links).
- Stripe is optional: fill in the three `STRIPE_*` settings and point a Stripe webhook at `/api/stripe/webhook`.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/auth/sign-up`, `/api/auth/sign-in` | Create an account / sign in → `{token}` |
| POST | `/api/auth/reset`, `/api/auth/reset/confirm` | Password reset |
| GET | `/api/workspace` | Everything the app shows, in one go |
| POST | `/api/ops` | All changes (papers, notes, collections, reminders…), up to 20 per request, all-or-nothing |
| POST/GET/DELETE | `/api/upload` | Attach / open / remove a PDF |
| GET | `/api/doi?doi=…` | Look up paper details on Crossref |
| DELETE | `/api/account` | Delete the account and all its data |
| GET/POST | `/api/billing/*`, `/api/stripe/webhook` | Stripe |
| GET/POST | `/api/admin/*` | Admin panel |

Every error comes back as `{"error": "message"}`.
