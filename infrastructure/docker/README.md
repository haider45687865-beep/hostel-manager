# Docker layout

Each application owns its Dockerfile and build context:

- `backend/Dockerfile` packages the FastAPI application and Python dependencies.
- `frontend/Dockerfile` builds Next.js with `NEXT_PUBLIC_API_URL` as a build
  argument.
- The root Compose files own the shared PostgreSQL, backend, and frontend
  service topology.

The app-level `.dockerignore` files exclude local environment files, caches,
and database files from image builds. Production Compose overrides require
externally supplied `PROD_*` values; `.env.example` contains development-only
defaults.
