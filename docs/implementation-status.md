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
  build, and container integration but do not deploy. The Vercel production
  backend build applies pending Alembic migrations; manual Neon, Render, and
  Netlify steps are in [deployment.md](deployment.md).
- The Next.js app rewrites `/api/v1` to `BACKEND_ORIGIN` so the `SameSite=Lax`
  auth cookie stays on the frontend origin (required when Netlify and Render
  use different hostnames).
- The frontend currently has login, signup-information, and portal routes,
  shared authentication UI, API client code, and role-aware portal navigation.
- The backend currently provides the authentication and domain APIs described
  below.

## Authentication and roles

- Login, current-user lookup, and logout are implemented under
  `/api/v1/auth`.
- Auth tokens are stored server-side in the database and delivered to the
  browser using an HTTP-only cookie scoped to `/api/v1`, so it accompanies
  authenticated domain requests as well as auth requests. `/auth/me` migrates
  existing auth-only cookies; login and logout clear the legacy cookie path.
  Login is credentialed from the frontend.
- Users have one required role stored directly on the user row. The validated
  roles are `super_admin`, `admin`, `manager`, `student`, and
  `parent_guardian`; the database constraint rejects other values.
- `super_admin` passes checks for `admin` access; admin users do not inherit
  `super_admin` access.
- Legacy role assignments are migrated by Alembic. Casbin rule and login
  history tables were removed by the migration documented in
  [database.md](database.md).
- Migration `20261223_0005` removes the role catalog table, copies supported
  role assignments onto users, and assigns `student` to previously unassigned
  users. New bootstrap admins receive `super_admin`; existing admins remain
  `admin`.
- Public self-signup and general-purpose role editing are not implemented.
  Authorized setup workflows create admin, manager, and student users with
  their intended roles; guardian account/link setup is not yet exposed in the
  portal. Role-aware portal navigation is not a substitute for backend
  authorization.
- The bootstrap-admin script provisions an account from environment
  configuration after migrations; it does not supply or embed a default
  production password.
- Review [the authentication guide](authentication.md) for
  route details, cookie behavior, and current limitations.

## Hostel operations

- Hostel owners and branches have explicit ownership. A super-admin creates a
  hostel and its admin owner; the admin creates branches and assigns one
  manager to each branch.
- Staff can create students, link one or more guardian accounts to a student,
  manage rooms and beds, and assign a student to one bed. A student can occupy
  at most one bed, and a bed can have at most one student. Room capacity is
  derived from its beds; staff can view and filter empty, partially occupied,
  and full rooms. Student and guardian room responses do not disclose total
  room capacity or occupancy counts.
- Super-admins create hostels and their admin owners. Admins create and manage
  branches in their own hostel, including assigning a branch manager. Admins
  can perform manager operations across all branches of their hostel; each
  manager is assigned to exactly one branch and is restricted to that branch.
- Attendance records alternate between `check_in` and `check_out`, starting
  with `check_in`. The rule uses UTC+05:00; records cannot be marked or
  corrected from midnight through 04:59 local time, and check-ins after 10 PM
  are marked late. Staff corrections recalculate subsequent statuses and
  create audit records.
- `POST /attendance/mark` does not yet support idempotency keys. A repeated
  request is a new attendance transition, so clients must not automatically
  retry a mark after an ambiguous network failure. Safe client/scanner retries
  remain outstanding work.
- Admins and managers can read, mark, and correct attendance only within
  their owned hostel or assigned branch. Students and guardians can read only
  their own or linked students' attendance; they cannot create or edit it.
  Biometric scanner attendance is not part of this implementation.
- Read API filters are constrained by the authenticated role: an admin cannot
  expand access by supplying another hostel's `hostel_id`, `branch_id`, or
  `student_user_id`; a manager remains branch-scoped; residents and guardians
  remain limited to their own or linked records. Super-admins retain
  platform-wide access. These rules are tested at the API layer as well as by
  PostgreSQL RLS.
- PostgreSQL RLS applies the same tenant and user boundaries at the database
  layer. Runtime database access must use the dedicated non-superuser account;
  migrations and initial super-admin provisioning use
  `MIGRATION_DATABASE_URL`.
- PostgreSQL RLS integration tests run through the container-integration CI
  workflow. SQLite unit tests cover deterministic attendance rules but do not
  prove RLS behavior.
- The portal displays scoped attendance, branches, rooms, and students.
  Super-admins can create hostels and admin accounts; admins can create
  branches and manager accounts in their hostels; admins and managers can
  create students, rooms, beds, and bed assignments within their authorized
  branches. Branch lists open branch-scoped room lists, and room bed details
  and staff actions are disclosed within each room. The API independently
  enforces these permissions.
- Staff can filter rooms by occupancy and view capacity/available-bed counts.
  Students and guardians have read-only views limited to their own or linked
  records; room capacity aggregates are hidden from them.

The following features remain unimplemented:

- Hostel/branch editing and guardian-link setup forms in the portal
- Login rate limiting
- Bookings and booking-based occupancy workflows
- Payments, invoices, or refunds
- Maintenance requests and work tracking
- Biometric attendance hardware integration

The portal exposes the implemented creation and assignment workflows, but is
not a general-purpose user/role administration system. Do not present
unimplemented features as available.

## Security implementation boundary

The security requirements in [AGENT.md](../AGENT.md) are mandatory
implementation guidance. They are not a certification or proof that all
possible security risks have been eliminated. For each new protected resource,
document its authorized roles/owners, enforce the policy server-side, and add
tests for unauthenticated requests, unauthorized roles, and attempts to access
another user's resource. Add idempotency protection to retryable operations
whose duplicate execution could have material side effects.
