# Backend agent instructions

- Read the repository-wide [AGENT.md](../AGENT.md) before starting; its
  security, testing, and documentation rules also apply to backend changes.
- Keep current implementation and security limitations documented in
  `../docs/implementation-status.md`; document repeatable backend procedures in
  `../docs/skills.md`.
- The backend is a FastAPI JSON API. The Next.js application in `../frontend` is the only product UI.
- Do not mount `AuthAdminSite` or add admin pages to the API. Keep the existing `fastapi_user_auth` library intact unless an explicitly requested change requires modifying it.
- Read `../docs/backend-setup.md` and `../docs/authentication.md` before changing app startup, authentication, database models, or migrations.
- Use Alembic for schema changes. Do not call `SQLModel.metadata.create_all()` from application startup.
- Read database credentials and auth configuration from environment variables; never commit `.env` or secrets.
- Run backend commands from this directory. Use `uvicorn app.main:app --reload` for local development and `alembic upgrade head` after starting PostgreSQL.
- Follow the current layout and implementation boundaries in [the architecture guide](../docs/architecture.md). Do not add empty directories or duplicate existing auth-library responsibilities; introduce a layer only when real functionality needs it.
