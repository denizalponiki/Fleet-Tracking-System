# Fleet Tracking System (FTS) frontend

React 18 · TypeScript · Vite · Tailwind CSS (`docs/srs/srs.md` §2, `docs/c4/README.md`). Screens and components follow the Figma file and `docs/ui_ux_flow_and_dashboard.md`.

## Run locally

Requires Node.js 22. From `frontend/`:

```bash
npm ci
```

Against the **Prism mock** (no backend needed), in two terminals:

```bash
npm run mock
```

```bash
npm run dev
```

Open http://localhost:5173. Prism answers with the examples in `docs/openapi.yaml`, so any email and a password of at least 8 characters sign you in. Because Prism always returns the same example user, the login page shows a **"Role (Prism mock only)"** picker on the dev server so the screens of all three roles can be tried. It is off when the dev server talks to the backend and is never shown in a production build.

Against the **backend** (`uvicorn` on port 8000, see `backend/README.md`): copy `.env.example` to `.env.local` and set

```bash
API_PROXY_TARGET=http://localhost:8000
API_PROXY_STRIP_PREFIX=false
```

## Scripts

| Script | What it does |
|---|---|
| `npm run dev` | Dev server; `/api/v1` is forwarded to Prism or the backend (`vite.config.ts`) |
| `npm run gen:api` | Regenerates `src/api/schema.d.ts` from `docs/openapi.yaml` (CI fails if it is out of date) |
| `npm run typecheck` | TypeScript check |
| `npm run lint` | ESLint (TypeScript and React hooks rules) |
| `npm test` / `npm run coverage` | Vitest + React Testing Library, coverage in `coverage/` |
| `npm run build` | Production build in `dist/` |

## Layout

```text
src/
├── api/          # typed client (openapi-fetch), RFC 9457 problem helper, generated schema.d.ts
├── auth/         # AuthContext (JWT in memory, ADR-005), ProtectedRoute
├── navigation/   # sidebar items per role
├── layout/       # AppShell, Sidebar
├── components/   # Button, Input, Chip, Banner, PageHeader (Figma components)
└── pages/        # one folder or file per screen
```

## Rules

- The browser never decides eligibility, maintenance or status: it shows what the API returns (`ui_ux_flow_and_dashboard.md` §5).
- Errors show the API's `title` and `detail`; status is always written as text, not only as colour (NFR-ACC-02).
- Every screen ships with its tests.
