# Docker layout

Each application owns its Dockerfile and build context:

- `backend/Dockerfile` packages the FastAPI application and Python dependencies.
- `frontend/Dockerfile` builds Next.js with `NEXT_PUBLIC_API_URL` and
  `BACKEND_ORIGIN` as build arguments. `/api/v1` is rewritten to
  `BACKEND_ORIGIN` so the auth cookie stays on the frontend origin.
- The root Compose files own the shared PostgreSQL, backend, and frontend
  service topology.
- The `admin-bootstrap` service is available only through the `bootstrap`
  profile. Run it after Alembic migrations with the `INITIAL_ADMIN_*` values
  supplied through `.env` locally or a deployment secret manager.

The app-level `.dockerignore` files exclude local environment files, caches,
and database files from image builds. Production Compose overrides require
externally supplied `PROD_*` values; `.env.example` contains development-only
defaults.
