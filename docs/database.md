# Database and migrations

## Current database ownership

PostgreSQL is the application database. The backend uses the existing
`sqlalchemy_database` integration with SQLModel models from the bundled
`fastapi_user_auth` package. Model registration is centralized through
`backend/app/db/models.py`.

The authentication schema contains users, roles, and database-backed tokens.
The browser receives a random token, but the database stores only its SHA-256
digest. Migration `20261222_0004` converts existing token rows in place so
their sessions remain usable after the updated backend is deployed. Downgrading
that migration deletes token rows because the original tokens cannot be
recovered.

Each user has an optional `role_id` foreign key to `auth_role.id`, so the
current model supports at most one role per user. The migrations seed the
`admin`, `manager`, `student`, and `parent_guardian` role catalog. Legacy
single-role Casbin assignments are copied to `role_id` by the third migration;
users without an assignment remain unassigned. That migration removes the
Casbin-rule and login-history tables. No hostel-specific student, room,
booking, payment, or maintenance models exist yet; add their models and schema
changes when those features are implemented.

Back up the database before applying the third migration: login-history rows
and Casbin permission policies are discarded. The migration stops rather than
choosing a role if an existing user has multiple distinct role assignments or
an assignment to a role missing from the catalog.

## Configuration

Set `DATABASE_URL` in the backend environment. Local processes use a URL with
`localhost:5432`; the backend container uses the Compose database hostname
`db`. The root `.env.example` is for local development only. Production
credentials and database URLs must come from a secure external environment.

## Applying and creating migrations

Run Alembic from `backend/` so `alembic.ini` and the `app` package resolve:

```bash
pdm run alembic current
pdm run alembic upgrade head
pdm run alembic revision --autogenerate -m "describe change"
```

With Docker Compose, use:

```bash
docker compose run --rm backend alembic upgrade head
```

Inspect every generated migration and test both upgrade and downgrade behavior
before applying changes to important data. Never edit an already-applied
migration; create a new revision instead.

The FastAPI lifespan does not call `create_all()`. A fresh database must be
migrated before database-backed routes are used.
