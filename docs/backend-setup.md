# Backend development

The backend is an independent FastAPI JSON API. The Next.js UI lives in
`../frontend`; the API does not mount the auth library's HTML admin interface.
The existing `fastapi_user_auth` package is used for user, role, token, and
authorization models and remains intact.

## Local development

Requirements: Python 3.11 (the tested backend runtime), PDM, and Docker Compose.
From the repository root, copy `.env.example` to `.env` for Compose. For local
processes, copy `backend/.env.example` to `backend/.env`.

For a pip-based runtime environment, install the declared backend dependencies
from this directory with `python -m pip install -r requirements.txt`. The file
pins the runtime versions currently validated by `pdm.lock`, including the
SQLAlchemy async dependencies. PDM remains the canonical option and also
supports the test group.

```bash
cd backend
pdm install -G test
cd ..
docker compose up -d db
docker compose --profile admin run --rm db-setup
cd backend
pdm run alembic upgrade head
pdm run uvicorn app.main:app --reload
```

The API is available at `http://localhost:8000`; OpenAPI docs are at `/docs`,
and `/health` is the liveness endpoint. Start the frontend separately from
`../frontend`. Same-origin `/api/v1` is rewritten to this process; see
[the deployment guide](deployment.md) for Neon/Render/Netlify.

Use `pdm run python -m app.cli` to provision the initial root account
interactively. It rejects duplicate setup and never uses a default password.

For the deployment admin account, set `INITIAL_ADMIN_USERNAME`,
`INITIAL_ADMIN_EMAIL`, and a unique `INITIAL_ADMIN_PASSWORD` (at least 12
characters) in `backend/.env`. From this directory, run:

```bash
pdm run python scripts/create_initial_admin.py
```

The script creates the account with the `super_admin` role and is safe to rerun. It
does not overwrite an existing account or change its password.
It requires the privileged `MIGRATION_DATABASE_URL`; do not provide this
credential to the backend runtime service.

## Database changes

Create and apply migrations from this directory:

```bash
pdm run alembic revision --autogenerate -m "describe change"
pdm run alembic upgrade head
```

Review generated migration files before applying them. The application does not
create tables at startup. `DATABASE_URL` is the non-superuser runtime
connection, and Alembic prefers `MIGRATION_DATABASE_URL`. See the
[database guide](database.md) for role provisioning and PostgreSQL RLS.

## Tests and lint

```bash
pdm run test
pdm run lint
```
