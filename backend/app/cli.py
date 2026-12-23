import asyncio
from getpass import getpass

from sqlalchemy import select, text
from sqlalchemy_database import AsyncDatabase

from app.core.config import settings
from fastapi_user_auth.auth import Auth
from fastapi_user_auth.auth.models import User, UserRole


async def create_initial_admin(password: str) -> None:
    if len(password) < 12:
        raise ValueError("Password must contain at least 12 characters.")
    if settings.migration_database_url is None:
        raise RuntimeError("MIGRATION_DATABASE_URL is required for initial administrator provisioning.")
    database = AsyncDatabase.create(settings.migration_database_url)
    auth = Auth(db=database)
    try:
        if database.engine.dialect.name == "postgresql":
            await database.async_execute(text("SELECT set_config('app.user_role', 'super_admin', true)"))
        existing_user = await database.async_scalar(select(User).where(User.username == "root"))
        if existing_user is not None:
            raise ValueError("The initial root account already exists.")

        user = User(
            username="root",
            password=auth.get_password_hash(password),
            role=UserRole.SUPER_ADMIN,
        )
        database.add(user)
        await database.async_commit()
    finally:
        await database.async_close()


def main() -> None:
    password = getpass("Initial root password (at least 12 characters): ")
    if len(password) < 12:
        raise SystemExit("Password must contain at least 12 characters.")
    if password != getpass("Confirm password: "):
        raise SystemExit("Passwords do not match.")

    asyncio.run(create_initial_admin(password))
    print("Initial root account created.")


if __name__ == "__main__":
    main()
