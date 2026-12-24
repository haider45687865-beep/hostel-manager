# Neon, Render, and Netlify deployment

GitHub Actions only tests; it does not deploy or migrate. Deploy from
`develop` (the default branch). `main` is older and lacks these deployment
changes.

Recommended platforms: Neon (PostgreSQL), Render (FastAPI), Netlify
(Next.js). Same-origin API proxying is required because the auth cookie is
`SameSite=Lax` and will not be sent from a Netlify site to a Render API host.

For each release: back up the database, run migrations, deploy the backend,
then deploy the frontend. `/health` does not check the database; a successful
login is the real smoke test.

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
strings and `DATABASE_URL_UNPOOLED`. Keep the owner URL off the Render service.

## 2. Backend (Render web service)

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

## 3. Frontend (Netlify)

`netlify.toml` at the repository root builds `frontend/` with Node 22. In
Netlify, set these and redeploy (both are read at build time):

```text
NEXT_PUBLIC_API_URL=/api/v1
BACKEND_ORIGIN=https://<your-api>.onrender.com
```

`frontend/next.config.ts` rewrites `/api/v1/:path*` to `BACKEND_ORIGIN`, so
the browser stays on the Netlify origin and sends the auth cookie. Local
`next start` uses `http://localhost:8000` when `BACKEND_ORIGIN` is unset.

The alternative is a custom domain with `app.example.com` and
`api.example.com` (shared parent domain) instead of the rewrite.

## Release checks

1. Back up Neon.
2. Apply Alembic migrations with the owner / unpooled URL.
3. Deploy Render, then Netlify.
4. Open `https://<your-api>.onrender.com/health`.
5. Log in on the Netlify site, refresh the page, and confirm the session
   survives.
6. Confirm one hostel admin cannot see another's data.

## Known limitations

- Login has no application-level rate limiting. Add it before exposing the
  app to untrusted users.
- `docker-compose.prod.yml` is a starting point for a single VPS, not a
  complete production deploy: add HTTPS and do not expose ports 3000 and 8000
  directly to the internet.
