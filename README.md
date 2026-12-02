# PaperTrail

A research-paper tracking workspace for graduate students, researchers, lecturers and research teams.

## Project layout

```
papertrail/
├── frontend/   ← Next.js app (UI). See frontend/README.md
├── backend/    ← Python API: FastAPI + SQLite/PostgreSQL. See backend/README.md
├── admin/      ← Standalone admin panel (frontend only). See admin/README.md
└── docs/       ← PaperTrail-Workflow.pdf (user flow + system flow)
```

## Run the backend

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000   # API docs: http://localhost:8000/docs
```

## Run the frontend

Copy `frontend/.env.example` to `frontend/.env.local` (it points at the backend on port 8000).
Without `NEXT_PUBLIC_API_URL` the app runs in demo mode only.


```bash
cd frontend
npm install
npm run dev        # http://localhost:3000
```

## Run the admin panel

```bash
cd admin
npm install
npm run dev        # http://localhost:3002/admin/login
```
