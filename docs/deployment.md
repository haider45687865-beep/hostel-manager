# Neon, Vercel/Render, and Netlify deployment

GitHub Actions only tests; it does not deploy. The Vercel backend build runs
Alembic before a production deployment. Deploy from `develop` (the default
branch). `main` is older and lacks these deployment changes.

The supplied production endpoints are Netlify (Next.js) and Vercel (FastAPI),
with Neon PostgreSQL. The Render section below documents an alternate backend
host. Same-origin API proxying is required because the auth cookie is
`SameSite=Lax` and will not be sent from a Netlify site directly to a separate
API host.

For each release: back up the database, deploy the backend, then deploy the
frontend. Vercel applies pending migrations as part of production backend
builds; preview builds never migrate production. `/health` does not check the
database; a successful login is the real smoke test.

## Local and production Docker Compose

Local Compose reads the root `.env` file and uses development-only defaults
from `.env.example`. Copy the example to `.env` to override them; do not use
those defaults for a shared deployment. Backend settings use `APP_ENV` to
select `.env.development`, `.env.staging`, or `.env.production`; set
`APP_ENV` in the process/deployment environment so it can select the file
before settings are loaded. Local defaults target `localhost`.

For the production overlay, copy `.env.production.example` to the ignored
`.env.production` file and provide every required `PROD_*` database and
frontend setting there, or inject them through the deployment secret manager.
Keep the runtime and migration PostgreSQL URLs separate; the migration URL is
for migrations and one-time bootstrap only. The Neon HTTPS Data API URL is not a
valid PostgreSQL connection string. The production frontend origin is
`https://hostel-manager-whvk.netlify.app`, which is the configured CORS origin.
The standalone frontend example proxies to
`https://hostel-manager-mu.vercel.app`; the Docker Compose production stack
instead defaults to its internal backend service. The production Compose
overlay is production-only; there is no staging Compose overlay.

Validate the merged configuration without printing resolved secrets. For a
Compose-managed PostgreSQL database, start the database and initialize its
runtime role first. If the production database is Neon, create its runtime
role with the SQL instructions above instead of running `db-setup`:

```bash
docker compose --env-file .env.production -f docker-compose.yml -f docker-compose.prod.yml config --quiet
docker compose --env-file .env.production -f docker-compose.yml -f docker-compose.prod.yml up -d --build --wait db
docker compose --env-file .env.production -f docker-compose.yml -f docker-compose.prod.yml --profile admin run --rm db-setup
```

Run pending migrations as a one-shot release step, then start or update the
application containers:

```bash
docker compose --env-file .env.production -f docker-compose.yml -f docker-compose.prod.yml --profile migration run --build --rm migrations
docker compose --env-file .env.production -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

The `migrations` service runs `alembic upgrade head` using
`PROD_MIGRATION_DATABASE_URL`; Alembic applies revisions not yet recorded in
`alembic_version`, including new revisions such as `20270101_0007`. The
runtime and migration URLs must target the same database. A normal `up`
does not run migrations automatically, so run the migration step before
updating the backend.

Never commit either `.env` file or put real credentials directly in Compose
YAML. The tracked `.env*.example` files contain placeholders/development-only
values.

## 1. Database (Neon)

Create the runtime role in the Neon SQL Editor as the owner, **before**
migrating. Use
[infrastructure/neon/create-app-role.sql](../infrastructure/neon/create-app-role.sql).
Do not create the role in the Neon Console: Console-created roles get
`neon_superuser`, which bypasses RLS and would expose data across hostels.

Do not run `infrastructure/docker/postgres/init/01-app-role.sh` against Neon.
That script sets `NOSUPERUSER` / `NOBYPASSRLS`, which only a superuser may
assign, and Neon's owner is not a superuser.

Then, from a Python 3.11 virtualenv on your machine, using the **owner** role
and the **direct (non-pooler)** host:

```bash
cd backend
pip install -r requirements.txt
export MIGRATION_DATABASE_URL='postgresql+asyncpg://neondb_owner:<pwd>@<direct-host>/neondb?ssl=require'
alembic upgrade head
INITIAL_ADMIN_PASSWORD='<12+ characters>' PYTHONPATH=. python scripts/create_initial_admin.py
```

`create_initial_admin.py` also accepts Neon's `postgresql://...?sslmode=require`
strings and `DATABASE_URL_UNPOOLED`. Keep the owner URL out of application
runtime configuration; Vercel exposes it only to production build steps.

## 2. Backend (Vercel production project)

Set the Vercel project Root Directory to `backend`. The backend's
`pyproject.toml` selects `app.main:app` as its FastAPI entrypoint and runs
`scripts/vercel_build.py` as the build step. The script runs
`alembic upgrade head` only when `VERCEL_ENV=production`; migration errors fail
the build and prevent that deployment from being published.

Set these variables in the Vercel **Production** environment only:

```text
APP_ENV=production
DATABASE_URL=<runtime PostgreSQL URL for the production database>
MIGRATION_DATABASE_URL=<direct, unpooled PostgreSQL URL for the same database>
CORS_ORIGINS=["https://hostel-manager-whvk.netlify.app"]
AUTH_TOKEN_TTL_SECONDS=259200
```

`MIGRATION_DATABASE_URL` must use a migration-capable role and Neon's direct
hostname (not `-pooler`). Keep it out of Preview and Development environments;
production builds fail clearly if neither it nor `DATABASE_URL_UNPOOLED` is
configured. The migration URL is used only by the build step. Continue using
the restricted application role in `DATABASE_URL`.

The migration runs before publishing the new deployment. As with any
pre-deployment migration, keep schema changes backward-compatible with the
currently serving version in case a later build step fails after the migration
has succeeded.

## 3. Backend (Render web service, alternate)

| Setting | Value |
| --- | --- |
| Branch / root directory | `develop` / `backend` |
| Build command | `pip install -r requirements.txt` |
| Start command | `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| Health check path | `/health` |

Environment variables:

```text
PYTHON_VERSION=3.11.11
APP_ENV=production
DATABASE_URL=postgresql://hostel_manager_app:<pwd>@<direct-host>/neondb?sslmode=require
CORS_ORIGINS=["https://<your-site>.netlify.app"]
AUTH_TOKEN_TTL_SECONDS=259200
```

`backend/runtime.txt` also pins Python 3.11.11. Render currently defaults to
3.14, and the pinned packages target 3.11.

Start with Neon's **direct** host. The pooled hostname is documented for
runtime traffic but has not been verified with asyncpg here; try it on staging
first.

Free Render instances sleep after 15 minutes idle, so the first request
afterwards is slow.

## 4. Frontend (Netlify)

`netlify.toml` at the repository root builds `frontend/` with Node 22. In
Netlify, set these and redeploy (both are read at build time):

```text
NEXT_PUBLIC_API_URL=/api/v1
BACKEND_ORIGIN=https://hostel-manager-mu.vercel.app
```

`frontend/next.config.ts` rewrites `/api/v1/:path*` to `BACKEND_ORIGIN`, so
the browser stays on the Netlify origin and sends the auth cookie. Local
`next start` uses `http://localhost:8000` when `BACKEND_ORIGIN` is unset.
If using the alternate Render backend above, replace `BACKEND_ORIGIN` with
that service's assigned host.

The alternative is a custom domain with `app.example.com` and
`api.example.com` (shared parent domain) instead of the rewrite.

## Release checks

1. Back up Neon.
2. Deploy the backend; verify its production build completed the Alembic step.
3. Deploy Netlify.
4. Open `https://hostel-manager-mu.vercel.app/health` (or your alternate API
   host's `/health` endpoint).
5. Log in on the Netlify site, refresh the page, and confirm the session
   survives.
6. Confirm one hostel admin cannot see another's data.

## Known limitations

- Login has no application-level rate limiting. Add it before exposing the
  app to untrusted users.
- `docker-compose.prod.yml` is a starting point for a single VPS, not a
  complete production deploy: add HTTPS and do not expose ports 3000 and 8000
  directly to the internet.
