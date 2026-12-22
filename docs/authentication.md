# Authentication

The API uses the existing `fastapi_user_auth` user model and its database-backed opaque token store. Each user has one optional `role_id` foreign key to the role catalog; the API does not use Casbin rules for role assignment. The browser receives a random bearer token in an HTTP-only `Authorization` cookie, while the database stores only its SHA-256 digest. Tokens can be revoked on logout; the API does not mount the library's HTML admin panel.

## Routes

Base path: `/api/v1/auth`

- `POST /login` accepts JSON `{ "username": "...", "password": "..." }`; success returns the public user profile and sets the auth cookie.
- `GET /me` returns the authenticated user's public profile and zero or one assigned portal role.
- `POST /logout` revokes the current token and clears the auth cookie.

The frontend must send credentialed requests so the browser includes the HTTP-only cookie. CORS origins are configured through `CORS_ORIGINS` and must match the frontend origin exactly.

## Security behavior and limitations

- Invalid credentials return the same `401` response.
- Inactive and soft-deleted users are rejected even if they still have an unexpired token.
- Token lifetime is controlled by `AUTH_TOKEN_TTL_SECONDS`; logout removes the server-side token.
- The fourth Alembic migration hashes existing token values in place, preserving active sessions when the new code is deployed. Run the migration and deploy the token-store change as one coordinated release; older application versions cannot look up hashed tokens. Downgrading this migration removes all token rows because the original token values cannot be recovered, requiring users to log in again.
- `APP_ENV=production` enables the cookie's `Secure` attribute. Production deployments must use HTTPS and a strong PostgreSQL credential.
- User registration is intentionally not exposed as a public endpoint. The portal role catalog (`admin`, `manager`, `student`, `parent_guardian`) is created by the second Alembic migration; assigning a role means setting the user's `role_id` to the corresponding `auth_role.id`. There is not yet a user/role assignment endpoint or UI for managers, students, or guardians. Existing users without a prior role remain unassigned; legacy single-role Casbin assignments are migrated, with `root` mapped to `admin`. Provision the deployment admin with `pdm run python scripts/create_initial_admin.py` after migrations. It reads `INITIAL_ADMIN_*` from the environment or local `.env`, requires a password of at least 12 characters, and never overwrites an existing account. The separate interactive `pdm run python -m app.cli` command creates a `root` username assigned the `admin` role.

This API uses the auth library's default bcrypt password hashing. Keep the password hash and token tables private and back up the database securely.
