# Paper Tracker — website (frontend)

React 18 + TypeScript + Vite, Tailwind CSS + shadcn/ui, TanStack Query + Axios, Zustand,
React Hook Form + Zod. Built phase by phase (see the "website phase N" placeholders in the app).

## Run it

1. Start the backend first (port 8000):
   ```
   cd ../backend
   .venv/bin/uvicorn app.main:app --port 8000 --reload
   ```
2. In another terminal:
   ```
   cd frontend
   cp .env.example .env   # first time only
   npm install            # first time only
   npm run dev            # http://localhost:3000
   ```

Port 3000 is required: the backend only allows requests from `http://localhost:3000`, and
invite / reset links point there.

## Commands

| command | what it does |
|---|---|
| `npm run dev` | start the dev server on port 3000 |
| `npm run build` | type-check and build to `dist/` |
| `npm run typecheck` | type-check only |
| `npm run lint` | ESLint |
| `npm test` | unit tests (Vitest) |
| `npm run gen:api` | regenerate `src/api/schema.d.ts` from the running backend's openapi.json |
| `npm run format` | Prettier |

## Folders

- `src/api/` — Axios client (token refresh), generated types, TanStack Query hooks per feature
- `src/components/ui/` — shadcn/ui components; `src/components/shared/` — our own shared pieces
- `src/features/<feature>/` — the pages of each feature (auth, documents, …)
- `src/layouts/` — PublicLayout, AppLayout (sidebar / bottom bar), AdminLayout
- `src/routes/` — the route list, the menu, and the role guards
- `src/stores/` — Zustand stores (signed-in user, theme)
- `src/lib/` — helpers (dates in Africa/Accra, money, roles)

## How sign-in works

The access token is kept in memory only. The refresh token is an httpOnly cookie set by the
backend; when the access token expires the client calls `/auth/refresh` once (with the
`X-CSRF-Token` header copied from the `pt_csrf` cookie) and retries the request.
