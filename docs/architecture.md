# Architecture

## Monorepo boundaries

The root Git repository contains two independently installable applications:

- `frontend/` is the Next.js and TypeScript browser application.
- `backend/` is the FastAPI JSON API and its Python package, tests, and
  migrations.

They have separate dependency manifests, Dockerfiles, and CI workflows.
PostgreSQL is shared infrastructure, started with the root Docker Compose
configuration.

## Frontend

Next.js configuration and static assets remain in the `frontend/` root.
App Router routes and layouts are under `frontend/src/app/`. The `@/*` TypeScript
alias resolves into `frontend/src/`. There is no existing feature/domain
implementation to subdivide into components, services, hooks, or feature
modules yet; add those as real code is introduced rather than maintaining
empty placeholder directories.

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
