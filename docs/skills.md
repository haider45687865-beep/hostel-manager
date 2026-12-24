# Repository skills and repeatable procedures

Use these playbooks for recurring work in this repository. Keep them aligned
with the actual commands and GitHub Actions workflows; update them when the
process changes.

## Cross-stack CI checks

Install dependencies as described in the root [README](../README.md), then run
the same check groups used by CI:

```bash
make lint
make test
make typecheck
make build
make compose-config
```

- `make lint` runs backend pre-commit hooks and frontend ESLint.
- `make test` runs backend pytest and frontend Vitest tests.
- `make typecheck` runs backend Mypy and frontend TypeScript checks.
- `make build` typechecks and creates the frontend production build.
- `make compose-config` validates the development Compose configuration.
- Container integration CI also validates the production Compose overlay,
  starts PostgreSQL and the application stack, applies Alembic migrations, and
  checks the API health endpoint. Run that workflow when changes affect
  containers, migrations, environment wiring, or service startup.

CI is organized by check type, not by application stack:

- `.github/workflows/lint.yml`
- `.github/workflows/test.yml`
- `.github/workflows/typecheck.yml`
- `.github/workflows/build.yml`
- `.github/workflows/containers.yml`

The shared setup is in `.github/actions/setup-monorepo/action.yml`. If a
dependency manifest, toolchain version, Make target, or check command changes,
update the setup action/workflow filters as needed and verify the corresponding
local command. Do not add production deployment behavior to GitHub Actions without an
explicit request. Manual Neon, Render, and Netlify steps live in
[deployment.md](deployment.md).

## Backend schema and authorization changes

1. Read [the database guide](database.md) and
   [the authentication guide](authentication.md).
2. Define resource ownership and allowed roles before implementing protected
   routes. Enforce policy in the backend, not only in the frontend.
3. Use an Alembic migration for every schema change; never edit an already
   applied migration or create tables during application startup.
4. Test migration upgrade behavior and relevant authorization cases, including
   denied cross-user access. For retryable side effects, test duplicate
   requests and enforce idempotency at the server/database boundary.
5. Update the schema and feature documentation under `docs/`.

The attendance mark endpoint currently has no idempotency-key contract. Do not
add automatic retries for it; document this limitation until a server-side
deduplication design and its concurrency tests are implemented.

## Authentication cookie scope regression

The browser auth token is an HTTP-only `Authorization` cookie. Keep its path
at `/api/v1` so the browser sends it to protected domain routes as well as
`/auth/me`; do not store the token in JavaScript, URLs, or logs. When changing
cookie settings or auth routing:

1. Preserve `SameSite=Lax`, the configured token TTL, and `Secure` in
   production. Login and logout must expire the legacy `/api/v1/auth` cookie.
   Cross-site Netlify/Render deploys must keep the Next.js `/api/v1` rewrite
   to `BACKEND_ORIGIN` (or a shared parent domain); do not point
   `NEXT_PUBLIC_API_URL` at a different site.
2. Keep `/auth/me` migration limited to requests authenticated by the legacy
   cookie; an explicit `Authorization` header should not be replaced by a new
   cookie.
3. Run `cd backend && .venv/bin/pytest tests/test_auth_cookie_scope.py` and
   `cd frontend && npm test`. The backend tests check cookie attributes,
   legacy-path migration/cleanup, logout revocation, and that token values are
   not included in the public login response.
4. For browser investigation, confirm the `/api/v1/auth/me` request succeeds
   and that the cookie path covers the requested API endpoint. Never copy or
   report the cookie value.

## Frontend route and API changes

1. Follow [the frontend agent guide](../frontend/AGENTS.md), including checking the
   installed Next.js documentation before using framework APIs.
2. Treat frontend state and role-based navigation as presentation only. The
   backend must independently authenticate and authorize every private
   operation.
3. Keep browser API URLs reachable to the browser. Do not use a
   Docker-network-only hostname in client-side configuration or expose secrets
   through `NEXT_PUBLIC_*`.
4. Add or update focused frontend tests and run `make lint`, `make test`,
   `make typecheck`, and `make build` as applicable.
5. Update the relevant feature/status documentation.

## Growing this playbook

When the same non-trivial task or failure mode occurs more than once, convert
the verified resolution into a short, repeatable procedure here (or a linked
document under `docs/`). Include prerequisites, commands, expected results, and
known limitations. Do not record secrets, personal data, or unverified
assumptions. Keep one-off workarounds out of the playbook unless they are
reproducible and still relevant.
