# Authentication

The API uses the existing `fastapi_user_auth` user model and its database-backed opaque token store. Each user has one required role stored directly in `auth_user.role`; accepted values are `super_admin`, `admin`, `manager`, `student`, and `parent_guardian`. The database check constraint rejects other values, and authorization checks use the user's role rather than Casbin assignments. The browser receives a random bearer token in an HTTP-only `Authorization` cookie, while the database stores only its SHA-256 digest. Tokens can be revoked on logout; the API does not mount the library's HTML admin panel.

## Routes

Base path: `/api/v1/auth`

- `POST /login` accepts JSON `{ "username": "...", "password": "..." }`; success returns the public user profile and sets the auth cookie.
- `GET /me` returns the authenticated user's public profile and zero or one assigned portal role.
- `POST /logout` revokes the current token and clears the auth cookie.

If the browser restores a portal page from its back-forward cache, the frontend
clears any stale sign-out progress state so the sign-out control remains usable.

The frontend must send credentialed requests so the browser includes the
HTTP-only cookie. The `Authorization` cookie uses `Path=/api/v1`, `SameSite=Lax`,
and the configured `AUTH_TOKEN_TTL_SECONDS`; it is marked `Secure` only when
`APP_ENV=production`. Its path covers both authentication and protected domain
routes such as attendance, branches, rooms, and students. CORS origins are
configured through `CORS_ORIGINS` and must match the frontend origin exactly
for direct browser-to-API calls. Split Netlify/Render hosts cannot share this
cookie; the Next.js app rewrites `/api/v1` to `BACKEND_ORIGIN` so the browser
stays on the frontend origin. Login is not rate-limited in application code.

The `/auth/me` response also migrates the former `/api/v1/auth` cookie path to
`/api/v1`, so existing sessions can continue working without a forced login.
Login and logout clear the former path to prevent stale duplicate cookies.

## Security behavior and limitations

- `super_admin` is the platform-wide administrator and can view and manage all
  hostels, branches, managers, residents, rooms/beds, and attendance. An
  `admin` is the owner of their own hostel: they can access only that hostel,
  all of its branches, the managers assigned to those branches, and its
  residents and attendance. A `manager` is limited to their single assigned
  branch. Admins do not inherit super-admin access and cannot view another
  admin's hostel or account.
- Students can read only their own resident, room/bed, and attendance data.
  Guardians can read only the residents explicitly linked to them and those
  residents' room/bed and attendance data. Neither role can manage attendance.
  Query filters such as `branch_id` or `student_user_id` narrow these scopes;
  they never grant access to otherwise hidden data.
- These boundaries are enforced by the API query layer and PostgreSQL RLS.
  The API-level checks also protect local SQLite development, where RLS is not
  available. Keep the runtime connection on the dedicated non-superuser role
  and apply the latest Alembic migration before deploying.
- Invalid credentials return the same `401` response.
- Inactive and soft-deleted users are rejected even if they still have an unexpired token.
- Token lifetime is controlled by `AUTH_TOKEN_TTL_SECONDS`; logout removes the server-side token.
- The fourth Alembic migration hashes existing token values in place, preserving active sessions when the new code is deployed. Run the migration and deploy the token-store change as one coordinated release; older application versions cannot look up hashed tokens. Downgrading this migration removes all token rows because the original token values cannot be recovered, requiring users to log in again.
- `APP_ENV=production` enables the cookie's `Secure` attribute. Production deployments must use HTTPS and a strong PostgreSQL credential.
- For PostgreSQL requests, the API sets transaction-local identity settings
  from the validated session token before loading protected user or hostel
  data. The backend runtime must connect as the dedicated non-superuser role
  without `BYPASSRLS`; using the database owner/superuser for API traffic
  defeats row-level policies. `MIGRATION_DATABASE_URL` is reserved for
  migrations and one-time super-admin provisioning.
- Public self-registration and general-purpose role editing are not exposed.
  Authorized setup flows create admin, manager, and student accounts with their
  corresponding roles; the portal does not yet create guardian accounts or
  guardian/student links. Migration `20261223_0005` maps existing role
  assignments to the user field and assigns `student` to previously unassigned
  users. Existing users assigned `admin` remain admins; the initial-admin
  scripts create new `super_admin` accounts. The deployment bootstrap command
  (`pdm run python scripts/create_initial_admin.py`) reads `INITIAL_ADMIN_*`
  from the environment or local `.env`, requires a password of at least 12
  characters, and never overwrites an existing account. The interactive
  `pdm run python -m app.cli` command creates the `root` username with the
  `super_admin` role.

This API uses the auth library's default bcrypt password hashing. Keep the password hash and token tables private and back up the database securely.
