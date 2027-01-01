# Hostel Manager

Hostel Manager is a monorepo containing an independent Next.js frontend and
FastAPI backend. The backend provides authentication plus tenant-scoped hostel,
branch, room/bed, student/guardian, and attendance APIs backed by PostgreSQL.

## Technology stack

- Frontend: Next.js, React, TypeScript
- Backend: FastAPI, Python, SQLAlchemy/SQLModel
- Database and migrations: PostgreSQL, Alembic
- Local infrastructure: Docker and Docker Compose
- CI: GitHub Actions

## Repository structure

```text
.
├── .github/workflows/       # Lint, test, typecheck, build, and container CI
├── AGENT.md                 # Shared rules for repository coding agents
├── backend/
│   ├── app/                 # FastAPI app, routes, settings, and database setup
│   ├── alembic/             # Versioned database migrations
│   ├── fastapi_user_auth/   # Existing auth implementation
│   └── tests/               # Existing backend/auth tests
├── docs/                    # Architecture, status, skills, and database guides
├── frontend/
│   ├── src/app/             # Next.js App Router
│   └── public/              # Static assets
├── infrastructure/docker/   # Container build and operation notes
├── docker-compose.yml       # Local development stack
├── docker-compose.prod.yml  # Production-oriented Compose overrides
└── netlify.toml             # Netlify frontend build and Next.js adapter
```

Application code is not duplicated to fill out planned feature directories.
Add feature modules and service/repository layers as functionality is built.

## Local development

Requirements: Node.js 22+, npm, Python 3.11 (the tested backend runtime), PDM,
and Docker Compose.

1. Configure the root Compose environment and local app environments:

   ```bash
   cp .env.example .env
   cp backend/.env.example backend/.env
   cp frontend/.env.example frontend/.env
   ```

   These examples contain development-only credentials. Never use them for a
   production deployment.

2. Install application dependencies:

   ```bash
   (cd backend && pdm install -G test)
   (cd frontend && npm ci)
   ```

3. Start PostgreSQL and run the backend locally:

   ```bash
   docker compose up -d db
   docker compose --profile admin run --rm db-setup
   (cd backend && pdm run alembic upgrade head)
   (cd backend && pdm run uvicorn app.main:app --reload)
   ```

4. In another terminal, run the frontend:

   ```bash
   (cd frontend && npm run dev)
   ```

The frontend is at <http://localhost:3000>, the API at <http://localhost:8000>,
and API docs at <http://localhost:8000/docs>. The frontend defaults to
`NEXT_PUBLIC_API_URL=/api/v1` and rewrites that path to `BACKEND_ORIGIN`
(`http://localhost:8000` locally) so the `SameSite=Lax` auth cookie stays on
the frontend origin. Direct `http://localhost:8000/api/v1` still works if you
keep the same host spelling (`localhost` vs `127.0.0.1`). Do not put the
Compose-only `backend` service name in `NEXT_PUBLIC_API_URL`.

To provision the initial root account, use `pdm run python -m app.cli` from
`backend/`. This command prompts for a password and does not create a default
credential.

To provision the deployment admin instead, set `INITIAL_ADMIN_USERNAME`,
`INITIAL_ADMIN_EMAIL`, and a unique `INITIAL_ADMIN_PASSWORD` of at least 12
characters in `backend/.env`, then run
`pdm run python scripts/create_initial_admin.py` from `backend/`. The command
is idempotent and refuses to change an existing account.

## Docker Compose

Start the full local stack:

```bash
cp .env.example .env
docker compose up -d --build db
docker compose --profile admin run --rm db-setup
docker compose --profile migration run --build --rm migrations
docker compose --profile bootstrap run --build --rm admin-bootstrap
docker compose up --build -d
```

The PostgreSQL data is stored in the named `postgres_data` volume. The backend
waits for the database health check. Migrations must run before starting the
API because its startup loads database-backed authorization policy.
Set a unique `INITIAL_ADMIN_PASSWORD` of at least 12 characters in the root
`.env` before running the one-shot bootstrap profile. It creates the configured
admin after migration and is deliberately not started automatically.

The development Compose file publishes the API and frontend on ports 8000 and
3000, respectively. It also exposes PostgreSQL on localhost:5432 for local
development tools.

Production overrides are available but do not deploy anything:

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d db
docker compose -f docker-compose.yml -f docker-compose.prod.yml --profile admin run --rm db-setup
docker compose -f docker-compose.yml -f docker-compose.prod.yml --profile migration run --build --rm migrations
docker compose -f docker-compose.yml -f docker-compose.prod.yml --profile bootstrap run --build --rm admin-bootstrap
docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build -d
```

Set the `PROD_*` variables required by `docker-compose.prod.yml` in a secure
environment before using the production configuration. Set
`PROD_NEXT_PUBLIC_API_URL=/api/v1` (and `PROD_BACKEND_ORIGIN` if the API is
not the Compose `backend` service) so the auth cookie stays on the frontend
origin. Run the migration command with the production Compose
files after the database is healthy and before starting the backend. Production
credentials must be strong, unique, and managed outside the repository.
Set the `INITIAL_ADMIN_*` values through the deployment secret manager before
running the bootstrap profile.

## Environment configuration

- Root `.env.example`: local Compose variables and development-only DB values;
  the initial admin password is intentionally blank.
- `backend/.env.example`: FastAPI settings for running the backend outside
  Docker.
- `frontend/.env.example`: browser-visible API base URL.

Actual `.env` files are ignored by Git. Variables prefixed with
`NEXT_PUBLIC_` are embedded in client-side JavaScript at build time; they must
not contain secrets.

## Database migrations

Run backend database commands from `backend/`:

```bash
pdm run alembic upgrade head
pdm run alembic current
pdm run alembic revision --autogenerate -m "describe change"
```

Review generated migrations before committing them. The application does not
create tables at startup. The runtime database account is a non-superuser role
with RLS enforced; migrations and one-time super-admin provisioning use
`MIGRATION_DATABASE_URL`. See [the database guide](docs/database.md).

## Testing and checks

```bash
make lint
make test
make typecheck
make build
make compose-config
```

`make test` runs the backend suite in `backend/tests/` and frontend tests in
`frontend/tests/`. `make typecheck` checks Python and TypeScript in one command.
GitHub Actions workflows are organized by check type; container integration
also validates Compose configuration, PostgreSQL RLS, migrations, and API
health.

## Documentation

- [Architecture](docs/architecture.md)
- [Implementation status and feature boundaries](docs/implementation-status.md)
- [Database and migrations](docs/database.md)
- [Neon, Vercel/Render, and Netlify deployment](docs/deployment.md)
- [Repository skills and CI checks](docs/skills.md)
- [AI agent guidance](AGENT.md)
- [Backend setup](docs/backend-setup.md)
- [Authentication](docs/authentication.md)
