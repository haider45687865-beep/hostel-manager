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
│   ├── db/               # Database session, auth registration, and domain models
│   ├── dependencies/     # Role and tenant-scope checks
│   ├── schemas/          # API request and response models
│   ├── services/         # Hostel and attendance business rules
│   ├── main.py           # FastAPI app, middleware, lifespan, health route
│   └── cli.py            # Interactive initial-user provisioning
├── alembic/versions/     # Versioned database schema changes
├── fastapi_user_auth/    # Existing auth, user, role, and token implementation
├── scripts/              # Operational scripts, including admin bootstrap
└── tests/                # Auth, domain rules, and PostgreSQL RLS integration tests

frontend/
├── src/
│   ├── app/              # Next.js App Router pages and root layout
│   ├── components/
│   │   ├── auth/         # Login and shared auth UI
│   │   └── portal/       # Role-aware portal and hostel workspace panels
│   └── services/         # Browser API client
├── public/               # Static assets
└── tests/                # Vitest and Testing Library tests
```

The backend does not currently have separate `models/` or `repositories/`
packages; SQLModel entities live in `app/db/`. The frontend does not currently have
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

`NEXT_PUBLIC_API_URL` is compiled into browser code at build time. Prefer the
same-origin path `/api/v1`, which Next.js rewrites to `BACKEND_ORIGIN` (local
default `http://localhost:8000`). Direct browser URLs such as
`http://localhost:8000/api/v1` still work when the frontend and API share a
host spelling. Do not put a Docker-network-only hostname in
`NEXT_PUBLIC_API_URL`.

## Backend

The existing FastAPI application is in `backend/app/`:

- `app/api/routes/` holds HTTP route modules.
- `app/core/` holds Pydantic settings.
- `app/db/` owns database initialization and SQLModel registration for auth
  and hostel-domain models.
- `app/dependencies/` enforces roles and branch/hostel ownership.
- `app/schemas/` defines request and response contracts.
- `app/services/` contains hostel, room, guardian-link, bed-allocation, and
  attendance rules.
- `app/main.py` configures the app, middleware, lifespan, and health route.

The bundled `backend/fastapi_user_auth/` package supplies the current user,
token, and authorization implementation. User roles are stored directly in
the user model as one of five validated values; the application schema no
longer has a role catalog table. PostgreSQL row-level security uses
transaction-local identity settings set by the authenticated API request.
The runtime database account is a separate non-superuser role; migrations and
one-time account provisioning use the privileged migration connection.

The current domain API supports hostel ownership, branch managers, student and
guardian links, rooms/beds, and attendance. Super-admins create hostels and
their admin owners; admins manage all branches in their hostel, while managers
are limited to their assigned branch. Staff can create rooms with beds, add
beds, create students, and assign students to beds. Room capacity is derived
from the number of beds, with occupancy based on assigned students. Staff can
filter rooms by empty, partially occupied, or full status. Student and guardian
responses omit aggregate room occupancy, and RLS limits their room/bed data to
their own or linked students. The portal displays scoped attendance,
branch/room/student data, and staff-only room occupancy filters. Super-admins
can create hostels and admin accounts; admins can create branches and manager
accounts for their hostels; staff can create students, rooms, beds, and bed
assignments within their authorized branches. Attendance controls are
available to staff while student and guardian views are read-only. Editing
hostels/branches, guardian-link setup forms, payments, bookings, maintenance,
and biometric scanner integration are not implemented.

Read endpoints apply ownership boundaries in their API queries: super-admins
see all tenants; admins see only their own hostel, branches, assigned
managers, residents, and attendance; managers see only their assigned branch;
students and guardians see only their own or linked resident data. Optional
branch and student filters can narrow, but never expand, those scopes.
PostgreSQL RLS provides a second enforcement layer; local SQLite development
relies on the API checks.

Database schema changes belong in Alembic migrations under
`backend/alembic/versions/`; the app does not create tables on startup.

## Local service topology

```text
Browser ── localhost:3000 ── Next.js frontend ── /api/v1 rewrite ── FastAPI :8000 ── db:5432
```

The browser calls `/api/v1` on the frontend origin by default; Next.js
rewrites those requests to the FastAPI process. Compose still publishes the
API on localhost:8000 for local tools. Only containers use Compose service
DNS (`db`) for backend-to-database connections. Compose waits for PostgreSQL
health before starting the API and uses a named volume for database
persistence. The root Compose files are the single source for database and
application services; the backend directory does not define a separate
Compose stack.

## CI

GitHub Actions are organized by check type: lint, tests, typecheck, frontend
build, and container integration. The lint, test, and typecheck workflows run
cross-stack Make targets; container integration validates both Compose
configurations, applies migrations, and checks API health. No workflow deploys
to production; see [deployment.md](deployment.md).
