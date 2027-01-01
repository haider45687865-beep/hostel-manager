# Database and migrations

## Current database ownership

PostgreSQL is the application database. The backend uses the existing
`sqlalchemy_database` integration with SQLModel models from the bundled
`fastapi_user_auth` package. Model registration is centralized through
`backend/app/db/models.py`.

The authentication schema contains users with a constrained role value and
database-backed tokens.
The browser receives a random token, but the database stores only its SHA-256
digest. Migration `20261222_0004` converts existing token rows in place so
their sessions remain usable after the updated backend is deployed. Downgrading
that migration deletes token rows because the original tokens cannot be
recovered.

Each user stores exactly one role directly in `auth_user.role`. The value is
restricted by the Python `UserRole` enum and a database check constraint to
`super_admin`, `admin`, `manager`, `student`, or `parent_guardian`. Migration
`20261223_0005` copies each assigned role from the old role catalog, assigns
`student` to users who previously had no role, and drops the `auth_role` table
and `role_id` foreign key. It stops before changing the schema if an assigned
user has an unsupported legacy role. The initial-admin provisioning scripts
assign `super_admin`; existing admin accounts remain `admin` until explicitly
changed.

Legacy single-role Casbin assignments were copied to `role_id` by the third
migration; the fifth migration then copies those values to `auth_user.role`.
The third migration also removes the Casbin-rule and login-history tables.

Migration `20261223_0006` creates hostel ownership, branches, rooms, beds,
student profiles, guardian/student links, attendance records, and attendance
audit records. Bookings, payments, and maintenance models are not implemented.
It adds PostgreSQL row-level security policies for these tables and
`auth_user`. Super-admins can access all tenants, admins are scoped to
their hostel, managers to their assigned branch, students to their own
assigned data, and guardians to linked children. Student attendance writes
are denied; only staff can create or correct attendance. SQLite does not
enforce these PostgreSQL policies. Migration `20270101_0007` extends the
`auth_user` read policy so staff can resolve manager profiles only for
branches visible to them. API-level scope tests and cross-tenant PostgreSQL
integration checks are both required.

Room capacity and occupancy are derived at request time from bed rows:
`capacity` is the number of beds, `occupied_beds` counts beds with an assigned
student, and `available_beds` is the difference. Staff room responses include
those counts and an `occupancy_status` of `empty`, `partially_occupied`, or
`full`; the `/rooms` endpoint accepts the same status as an optional filter.
Student and guardian responses do not include aggregate occupancy metadata.

The backend runtime must connect as the dedicated `APP_DB_USER`, configured
with `NOSUPERUSER` and `NOBYPASSRLS` on local Docker Postgres (where the owner
is a superuser). On Neon, create that role in the SQL Editor with
[infrastructure/neon/create-app-role.sql](../infrastructure/neon/create-app-role.sql)
instead of the Docker init script or the Neon Console; Console-created roles
receive `neon_superuser` and bypass RLS. `DATABASE_URL` is the runtime
connection; `MIGRATION_DATABASE_URL` is reserved for migrations and one-time
super-admin provisioning. Do not configure the application service with the
migration/owner credential: PostgreSQL superusers and roles with `BYPASSRLS`
ignore row-level security.

Back up the database before applying migrations that discard data. Migration
`20261222_0003` removes login-history rows and Casbin permission policies; the
role migration preserves assigned supported roles but assigns unassigned
users to `student`. Downgrading `20261223_0005` is blocked while any user has
`super_admin`, as that role does not exist in the legacy catalog.

## Configuration

Set `DATABASE_URL` to the pooled Neon URL for runtime traffic and
`MIGRATION_DATABASE_URL` to the direct, unpooled URL for Alembic and
one-time administrator provisioning. If the deployment provides Neon's
`DATABASE_URL_UNPOOLED` variable instead, the backend uses it as the migration
URL. Standard Neon `postgresql://` strings are normalized for the asyncpg
driver, including Neon's `sslmode` and `channel_binding` query parameters.
The same normalization applies to Alembic and `scripts/create_initial_admin.py`,
so `postgresql+asyncpg://...?ssl=require` and `DATABASE_URL_UNPOOLED` are
accepted. See [the deployment guide](deployment.md) for Neon, Render, and
Netlify.

The Neon Data API URL (an HTTPS endpoint ending in `/rest/v1`) is not a
PostgreSQL connection string and cannot be used as `DATABASE_URL`. Use the
PostgreSQL connection string from the Neon project's connection details.
Local Compose builds runtime and migration URLs from separate credentials and
host/database settings, so reserved characters in passwords are URL-encoded
correctly rather than interpolated into a connection URI in YAML.

The root `.env.local` is the Neon CLI's local production-branch connection
file. Backend-specific credentials belong in ignored `backend/.env.production`
and `backend/.env.staging` files for local operations, or in the deployment
platform's secret manager. Never commit either file. Local Compose settings
remain separate and use `localhost:5432` or the Compose `db` hostname.

The `staging` Neon branch is a persistent copy of `production`; other new
non-default branches created through `neon checkout` expire after seven days.
Use staging URLs with `DATABASE_URL` and `MIGRATION_DATABASE_URL` in staging
deployments, and production URLs only for production.

## Applying and creating migrations

Run Alembic from `backend/` so `alembic.ini` and the `app` package resolve.
Alembic prefers `MIGRATION_DATABASE_URL`:

```bash
pdm run alembic current
pdm run alembic upgrade head
pdm run alembic revision --autogenerate -m "describe change"
```

With Docker Compose, provision the runtime role and run migrations using:

```bash
docker compose --profile admin run --rm db-setup
docker compose --profile migration run --build --rm migrations
```

Writing a migration file does not run it on Neon. The FastAPI startup command
does not run Alembic. Vercel production builds now invoke
`alembic upgrade head` before publishing; preview builds skip migrations.
Configure `MIGRATION_DATABASE_URL` (or `DATABASE_URL_UNPOOLED`) as a
Production-only Vercel variable, using a direct unpooled migration URL to the
same database as `DATABASE_URL`. Run migrations against staging first and
review the migration before merging it for production. For manual operations,
always use the direct unpooled migration URL. Inspect generated migrations and
test upgrade and downgrade behavior before applying changes to important data.
Never edit an already-applied migration; create a new revision instead.

The FastAPI lifespan does not call `create_all()`. A fresh database must be
migrated before database-backed routes are used.
