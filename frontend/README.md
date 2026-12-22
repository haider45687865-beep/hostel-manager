# Hostel Manager frontend

This is the Next.js UI for Hostel Manager. Application code is under `src/`;
static assets remain in the root `public/` directory. See the [root README](../README.md)
for monorepo setup and the [architecture guide](../docs/architecture.md).

## Local development

```bash
npm ci
cp .env.example .env
npm run dev
```

Open <http://localhost:3000>. `NEXT_PUBLIC_API_URL` must be the API URL that a
browser can reach, such as `http://localhost:8000/api/v1`; do not use a
Docker-only service name in this setting. For cookie-based auth, keep the host
the same in both URLs (`localhost` with `localhost`); mixing `localhost` and
`127.0.0.1` makes the browser omit the `SameSite=Lax` auth cookie.

The sign-in screen uses the backend's cookie-based auth API. The portal shell
uses the authenticated user's assigned role. The sign-up screen is an
information-only placeholder because public registration is not enabled by
the backend yet.

## Validation

```bash
npm test
npm run lint
npm run typecheck
npm run build
```
