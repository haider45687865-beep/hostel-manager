# Architecture

## Monorepo boundaries

The root Git repository contains two independently installable applications:

- `frontend/` is the Next.js and TypeScript browser application.
- `backend/` is the FastAPI JSON API and its Python package, tests, and
  migrations.

They have separate dependency manifests and Dockerfiles. CI checks are
organized by check type and cover both applications where appropriate.
PostgreSQL is shared infrastructure, started with the root Docker Compose
configuration.

## Current repository layout

These trees describe the implementation that exists today, not a required
target structure. Add directories when real functionality needs them; do not
create empty placeholders.

```text
backend/
├── app/
│   ├── api/routes/       # FastAPI route modules
│   ├── core/             # Application settings and configuration
│   ├── db/               # Database session and auth model registration
│   ├── main.py           # FastAPI app, middleware, lifespan, health route
│   └── cli.py            # Interactive initial-user provisioning
├── alembic/versions/     # Versioned database schema changes
├── fastapi_user_auth/    # Existing auth, user, role, and token implementation
├── scripts/              # Operational scripts, including admin bootstrap
└── tests/                # Auth, role, and bootstrap tests

frontend/
├── src/
│   ├── app/              # Next.js App Router pages and root layout
│   ├── components/
│   │   ├── auth/         # Login and shared auth UI
│   │   └── portal/       # Role-aware portal UI
│   └── services/         # Browser API client
├── public/               # Static assets
└── tests/                # Vitest and Testing Library tests
```

The backend does not currently have separate `models/`, `schemas/`,
`services/`, or `repositories/` packages. The frontend does not currently have
`features/`, `hooks/`, `lib/`, `types/`, or `utils/` modules. Existing
responsibilities and implementation status are described below; do not add
duplicate layers to match a proposed structure.

## Frontend

Next.js configuration and static assets remain in the `frontend/` root.
App Router routes and layouts are under `frontend/src/app/`. The `@/*` TypeScript
alias resolves into `frontend/src/`. The current reusable UI is in
`frontend/src/components/`, and API communication is in
`frontend/src/services/`. Add further feature, hook, library, type, or utility
modules only when real functionality calls for them.

`NEXT_PUBLIC_API_URL` is compiled into browser code at build time. It must name
an API origin reachable from a user's browser (for example
`http://localhost:8000/api/v1` for local Compose), not a Docker network alias.

## Backend

The existing FastAPI application is in `backend/app/`:

- `app/api/routes/` holds HTTP route modules.
- `app/core/` holds Pydantic settings.
- `app/db/` owns database initialization and SQLModel registration for the
  existing auth models.
- `app/main.py` configures the app, middleware, lifespan, and health route.

The bundled `backend/fastapi_user_auth/` package supplies the current user,
role, token, and authorization models. Existing tests under `backend/tests/`
exercise that auth implementation. There are not yet hostel-domain services,
repositories, or schemas to reorganize.

Database schema changes belong in Alembic migrations under
`backend/alembic/versions/`; the app does not create tables on startup.

## Local service topology

```text
Browser ── localhost:3000 ── Next.js frontend
   │
   └────── localhost:8000 ── FastAPI backend ── db:5432 ── PostgreSQL
```

The frontend browser calls the host-published API URL. Only containers use
Compose service DNS (`db`) for backend-to-database connections. Compose waits
for PostgreSQL health before starting the API and uses a named volume for
database persistence.

## CI

GitHub Actions are organized by check type: lint, tests, typecheck, frontend
build, and container integration. The lint, test, and typecheck workflows run
cross-stack Make targets; container integration validates both Compose
configurations, applies migrations, and checks API health. No workflow deploys
to production.
