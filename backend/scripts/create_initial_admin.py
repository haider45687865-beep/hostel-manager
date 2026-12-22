import asyncio
from typing import Optional

from pydantic import EmailStr, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import or_, select

from app.db.session import auth, database
from fastapi_user_auth.auth.models import Role, User


class BootstrapSettings(BaseSettings):
    initial_admin_username: str = "admin@heaven.ai"
    initial_admin_email: Optional[EmailStr] = "admin@heaven.ai"
    initial_admin_password: Optional[SecretStr] = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


async def provision_admin(username: str, email: Optional[str], password: str) -> bool:
    username = username.strip()
    if not username:
        raise ValueError("INITIAL_ADMIN_USERNAME must not be empty.")
    if len(password) < 12:
        raise ValueError("INITIAL_ADMIN_PASSWORD must contain at least 12 characters.")

    admin_role = await database.async_scalar(select(Role).where(Role.key == "admin"))
    if admin_role is None:
        raise RuntimeError("Run Alembic migrations before provisioning the admin.")

    conditions = [User.username == username]
    if email:
        conditions.append(User.email == email)
    existing_user = await database.async_scalar(select(User).where(or_(*conditions)))
    if existing_user is not None:
        same_identity = existing_user.username == username and (email is None or existing_user.email == email)
        if same_identity and existing_user.role_id == admin_role.id:
            return False
        raise ValueError("The configured admin username or email belongs to another account; " "no account was changed.")

    user = User(
        username=username,
        email=email,
        password=auth.get_password_hash(password),
        is_active=True,
        role_id=admin_role.id,
    )
    database.add(user)
    await database.async_commit()
    return True


async def run() -> bool:
    try:
        settings = BootstrapSettings()
        password = settings.initial_admin_password.get_secret_value() if settings.initial_admin_password is not None else ""
        return await provision_admin(
            username=settings.initial_admin_username,
            email=str(settings.initial_admin_email) if settings.initial_admin_email is not None else None,
            password=password,
        )
    finally:
        await database.async_close()


def main() -> None:
    try:
        created = asyncio.run(run())
    except (RuntimeError, ValueError) as error:
        raise SystemExit(str(error)) from error

    if created:
        print("Initial admin account created.")
    else:
        print("Initial admin account already exists; no changes made.")


if __name__ == "__main__":
    main()
