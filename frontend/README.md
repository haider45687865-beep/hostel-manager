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

Open <http://localhost:3000>. `NEXT_PUBLIC_API_URL=/api/v1` is same-origin and
is rewritten to `BACKEND_ORIGIN` (default `http://localhost:8000`). Do not use
a Docker-only service name in `NEXT_PUBLIC_API_URL`. If you point the browser
at the API host directly, keep the same host spelling (`localhost` with
`localhost`); mixing `localhost` and `127.0.0.1` makes the browser omit the
`SameSite=Lax` auth cookie.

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
