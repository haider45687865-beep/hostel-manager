# Authentication

The API uses the existing `fastapi_user_auth` user and Casbin models with its database-backed opaque token store. Tokens can be revoked on logout, and the API sets them in an HTTP-only `Authorization` cookie rather than mounting the library's HTML admin panel.

## Routes

Base path: `/api/v1/auth`

- `POST /login` accepts JSON `{ "username": "...", "password": "..." }`; success returns the public user profile and sets the auth cookie.
- `GET /me` returns the authenticated user's public profile.
- `POST /logout` revokes the current token and clears the auth cookie.

The frontend must send credentialed requests so the browser includes the HTTP-only cookie. CORS origins are configured through `CORS_ORIGINS` and must match the frontend origin exactly.

## Security behavior and limitations

- Invalid credentials return the same `401` response.
- Inactive and soft-deleted users are rejected even if they still have an unexpired token.
- Token lifetime is controlled by `AUTH_TOKEN_TTL_SECONDS`; logout removes the server-side token.
- `APP_ENV=production` enables the cookie's `Secure` attribute. Production deployments must use HTTPS and a strong PostgreSQL credential.
- User registration is intentionally not exposed as a public endpoint. Provision the initial root account interactively with `pdm run python -m app.cli`; it rejects duplicate setup and never uses a default password.

This API uses the auth library's default bcrypt password hashing. Keep the password hash and token tables private and back up the database securely.
