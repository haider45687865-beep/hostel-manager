# Backend

The backend is the Hostel Manager FastAPI JSON API. It uses PostgreSQL,
SQLAlchemy/SQLModel, and Alembic; authentication and hostel-domain
authorization are enforced by the API and database policies.

## Setup

From this directory, install dependencies and run the API:

```bash
pdm install -G test
pdm run alembic upgrade head
pdm run uvicorn app.main:app --reload
```

For pip-based environments, install the pinned runtime dependencies with
`python -m pip install -r requirements.txt`. Start PostgreSQL and configure
`DATABASE_URL`, `MIGRATION_DATABASE_URL`, and the other backend settings before
running migrations. Never use the privileged migration connection for API
runtime traffic.

## Tests and checks

```bash
pdm run test
pdm run lint
pdm run typecheck
```

The PostgreSQL row-level-security integration test requires a running
PostgreSQL database and `HOSTEL_RLS_ADMIN_URL`; container CI provisions and
runs it. See [the backend setup guide](../docs/backend-setup.md),
[authentication](../docs/authentication.md), [database and migrations](../docs/database.md),
[implementation status](../docs/implementation-status.md), and
[repeatable checks](../docs/skills.md).
