import asyncio
from getpass import getpass

from sqlalchemy import select

from app.db.session import auth, database
from fastapi_user_auth.auth.models import User


async def create_initial_admin(password: str) -> None:
    if len(password) < 12:
        raise ValueError("Password must contain at least 12 characters.")
    existing_user = await database.async_scalar(select(User).where(User.username == "root"))
    if existing_user is not None:
        raise ValueError("The initial root account already exists.")

    user = await auth.create_role_user("root", commit=False)
    user.password = auth.get_password_hash(password)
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
