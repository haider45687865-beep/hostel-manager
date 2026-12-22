# Implementation status

This page describes the implemented scope, not a roadmap or a guarantee that a
feature is production-ready. Update it when behavior or feature availability
changes.

## Applications and infrastructure

- The root repository contains independent Next.js/TypeScript and
  FastAPI/Python applications.
- PostgreSQL is the application database; SQLAlchemy/SQLModel models and
  Alembic migrations are maintained by the backend.
- Docker Compose provides local development and a production-oriented
  configuration. GitHub Actions validate lint, tests, typechecks, frontend
  build, and container integration. No production deployment workflow is
  configured.
- The frontend currently has login, signup-information, and portal routes,
  shared authentication UI, API client code, and role-aware portal navigation.
- The backend currently provides the API and authentication surface described
  below. It does not yet implement hostel operations.

## Authentication and roles

- Login, current-user lookup, and logout are implemented under
  `/api/v1/auth`.
- Auth tokens are stored server-side in the database and delivered to the
  browser using an HTTP-only cookie. Login is credentialed from the frontend.
- Users have an optional `role_id` foreign key to the role catalog. The seeded
  roles are `admin`, `manager`, `student`, and `parent_guardian`.
- Legacy role assignments are migrated by Alembic. Casbin rule and login
  history tables were removed by the migration documented in
  [database.md](database.md).
- Public signup and UI/API role-assignment management are not implemented.
  Role-aware portal navigation is not a substitute for backend authorization.
- The bootstrap-admin script provisions an account from environment
  configuration after migrations; it does not supply or embed a default
  production password.
- Review [the authentication guide](authentication.md) for
  route details, cookie behavior, and current limitations.

## Not implemented yet

There are no domain workflows, APIs, schemas, or database models yet for:

- Hostel student profiles and management
- Room inventory and allocation
- Bookings and occupancy
- Payments, invoices, or refunds
- Maintenance requests and work tracking
- Parent/guardian relationships and scoped access to a student's data
- Administrative user/role assignment screens or endpoints

Do not present these as available features or imply that their access-control
policies are already implemented. Before adding them, define ownership and
role-specific access rules, implement enforcement in backend routes/services,
and test both permitted and denied cross-user access.

## Security implementation boundary

The security requirements in [AGENT.md](../AGENT.md) are mandatory
implementation guidance. They are not a certification or proof that all
possible security risks have been eliminated. For each new protected resource,
document its authorized roles/owners, enforce the policy server-side, and add
tests for unauthenticated requests, unauthorized roles, and attempts to access
another user's resource. Add idempotency protection to retryable operations
whose duplicate execution could have material side effects.
