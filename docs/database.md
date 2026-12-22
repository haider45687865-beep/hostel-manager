# Database and migrations

## Current database ownership

PostgreSQL is the application database. The backend uses the existing
`sqlalchemy_database` integration with SQLModel models from the bundled
`fastapi_user_auth` package. Model registration is centralized through
`backend/app/db/models.py`.

The current migration creates the authentication user, role, Casbin rule,
login-history, and token tables. No hostel-specific student, room, booking,
payment, or maintenance models exist yet; add their models and schema changes
when those features are implemented.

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
