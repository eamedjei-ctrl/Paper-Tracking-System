# Paper Tracker — frontend

React + TypeScript app (built with Vite) for Paper Tracker: sign up, sign in,
manage people, invitations and organization details.

## Run it

1. Start the backend first (it must be on port 8000):
   ```
   cd ../backend
   .venv/bin/uvicorn app.main:app --port 8000
   ```
2. In another terminal:
   ```
   cd frontend
   cp .env.example .env   # first time only
   npm install            # first time only
   npm run dev
   ```
3. Open http://localhost:3000

The dev server always uses port 3000, because the backend only allows
requests from `http://localhost:3000`, and invite/reset links point there.

## Other commands

- `npm run build` — type-check and build to `dist/`
- `npm run typecheck` — type-check only

## Where things live

- `src/api/client.ts` — talks to the backend (adds the token, refreshes it when it expires)
- `src/auth/AuthContext.tsx` — who is signed in; login / signup / logout
- `src/components/` — layout, route guards, badges, toasts, form errors
- `src/pages/` — one file per screen
- `src/styles.css` — all styles (light and dark mode)
