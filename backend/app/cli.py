import asyncio
from getpass import getpass

from sqlalchemy import select

from app.db.session import auth, database
from fastapi_user_auth.auth.models import Role, User


async def create_initial_admin(password: str) -> None:
    if len(password) < 12:
        raise ValueError("Password must contain at least 12 characters.")
    existing_user = await database.async_scalar(select(User).where(User.username == "root"))
    if existing_user is not None:
        raise ValueError("The initial root account already exists.")

    admin_role = await database.async_scalar(select(Role).where(Role.key == "admin"))
    if admin_role is None:
        raise RuntimeError("Run Alembic migrations before provisioning the admin.")

    user = User(
        username="root",
        password=auth.get_password_hash(password),
        role_id=admin_role.id,
    )
    database.add(user)
    await database.async_commit()


async def _create_initial_admin(password: str) -> None:
    try:
        await create_initial_admin(password)
    finally:
        await database.async_close()


def main() -> None:
    password = getpass("Initial root password (at least 12 characters): ")
    if len(password) < 12:
        raise SystemExit("Password must contain at least 12 characters.")
    if password != getpass("Confirm password: "):
        raise SystemExit("Passwords do not match.")

    asyncio.run(_create_initial_admin(password))
    print("Initial root account created.")


if __name__ == "__main__":
    main()
