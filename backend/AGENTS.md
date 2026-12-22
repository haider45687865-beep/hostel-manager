# Backend agent instructions

- The backend is a FastAPI JSON API. The Next.js application in `../frontend` is the only product UI.
- Do not mount `AuthAdminSite` or add admin pages to the API. Keep the existing `fastapi_user_auth` library intact unless an explicitly requested change requires modifying it.
- Read `docs/setup.md` and `docs/authentication.md` before changing app startup, authentication, database models, or migrations.
- Use Alembic for schema changes. Do not call `SQLModel.metadata.create_all()` from application startup.
- Read database credentials and auth configuration from environment variables; never commit `.env` or secrets.
- Run backend commands from this directory. Use `uvicorn app.main:app --reload` for local development and `alembic upgrade head` after starting PostgreSQL.
