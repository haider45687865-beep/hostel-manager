# Repository guide for AI agents

This repository is a monorepo with two independently maintained applications.
Read this guide before making changes, then follow the application-specific
instructions:

- Backend: [backend/AGENTS.md](backend/AGENTS.md)
- Frontend: [frontend/AGENTS.md](frontend/AGENTS.md)
- Current implementation and feature boundaries:
  [docs/implementation-status.md](docs/implementation-status.md)
- Repository procedures and CI skills:
  [docs/skills.md](docs/skills.md)

## Work rules

- Inspect the relevant implementation, tests, configuration, and documentation
  before editing. Preserve existing behavior unless the task asks to change it.
- Make the smallest complete change. Reuse established patterns and avoid
  placeholder files, duplicate layers, and unrelated cleanup.
- Keep backend and frontend responsibilities separate. Do not expose internal
  services, credentials, or development-only endpoints to browsers or public
  networks.
- Treat validation and authorization as server responsibilities. Never rely on
  UI visibility, a submitted user ID, or a role claim supplied by the client
  to grant access.
- Read only data the authenticated identity is authorized to see, and return
  only fields needed by the operation. Prevent one user's records from being
  exposed or changed by another user unless an explicitly documented role
  policy grants that access. Apply checks to every route and object identifier.
- Keep `GET` requests read-only: do not mutate state or trigger consequential
  actions through `GET`. Require authentication and authorization for reads of
  private data as well as for mutations.
- Keep authentication and authorization explicit and deny by default. Verify
  identity using the existing trusted backend auth dependency; enforce the
  assigned role and resource ownership in backend code. Do not weaken checks to
  make a UI flow work.
- Handle credentials and tokens as secrets. Never log, return, commit, or put
  them in browser storage, URLs, screenshots, or test output. Use the existing
  password hashing and server-side token lifecycle. Preserve cookie security
  settings, expiry, revocation, and origin/CORS protections; do not introduce
  alternate login paths without documenting and testing them.
- Keep API keys and other secrets out of public files, source code, frontend
  bundles, and `NEXT_PUBLIC_*` variables. Load local secrets from ignored
  `.env` files; use the deployment secret manager or protected environment
  variables outside local development. Commit only blank or safe example
  values in `.env.example` files, and never commit actual `.env` files.
- Design retryable state-changing operations (for example bookings, payments,
  and provisioning) to be idempotent where duplicate execution could cause
  duplicate records, charges, or side effects. Enforce this with appropriate
  database constraints/transactions and test retries; do not rely only on a
  frontend button being disabled.
- Do not add external platforms, services, callbacks, or data sharing without
  explicit task scope. Keep development, CI, and production configuration
  separate; never add production secrets or automatic deployment.
- Use Alembic for schema changes. Preserve existing migrations and auth
  behavior; never use startup-time schema creation as a substitute for a
  migration.
- Update the relevant documentation under `docs/` whenever implementation,
  behavior, setup, schema, security assumptions, or feature status changes.
  Update [docs/implementation-status.md](docs/implementation-status.md) when
  feature availability or limitations change.
- When a useful procedure recurs or is likely to recur, add or improve its
  reusable playbook in [docs/skills.md](docs/skills.md), rather than leaving
  one-off instructions only in chat. Keep application-specific rules in their
  respective `AGENTS.md` files.
- Add focused tests for new behavior and security boundaries, especially
  unauthenticated access, role denial, cross-user access, credential/token
  handling, and idempotent retries when relevant.
- Before completion, run the applicable root Make targets and CI-equivalent
  checks described in [docs/skills.md](docs/skills.md). Report commands that
  could not be run and any remaining security or operational limitations.

## Documentation layout

Keep maintained project documentation under `docs/`. Link to it from the root
README and from the relevant application `AGENTS.md`; avoid duplicating long
guides in multiple places. The application-specific `AGENTS.md` files remain
the entry points for their respective toolchains.
