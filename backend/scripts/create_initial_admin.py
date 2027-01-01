import asyncio
from typing import Optional

from pydantic import AliasChoices, EmailStr, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import or_, select, text
from sqlalchemy_database import AsyncDatabase

from app.core.config import (
    build_postgres_url,
    discover_env_files,
    normalize_postgres_url,
    rewrite_loopback_host,
)
from fastapi_user_auth.auth import Auth
from fastapi_user_auth.auth.models import User, UserRole


class BootstrapSettings(BaseSettings):
    initial_admin_username: str = "admin@heaven.ai"
    initial_admin_email: Optional[EmailStr] = "admin@heaven.ai"
    initial_admin_password: Optional[SecretStr] = None
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "hostel_manager"
    postgres_user: Optional[str] = None
    postgres_password: Optional[str] = None
    migration_database_url: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("MIGRATION_DATABASE_URL", "DATABASE_URL_UNPOOLED"),
    )

    model_config = SettingsConfigDict(
        env_file=discover_env_files(),
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    @field_validator("migration_database_url", mode="before")
    @classmethod
    def apply_normalize_postgres_url(cls, value: Optional[str]) -> Optional[str]:
        return normalize_postgres_url(value)

    @model_validator(mode="after")
    def apply_runtime_database_host(self) -> "BootstrapSettings":
        if self.migration_database_url:
            object.__setattr__(
                self,
                "migration_database_url",
                rewrite_loopback_host(self.migration_database_url, self.postgres_host, self.postgres_port),
            )
        elif self.postgres_user and self.postgres_password:
            object.__setattr__(
                self,
                "migration_database_url",
                build_postgres_url(
                    self.postgres_user,
                    self.postgres_password,
                    self.postgres_host,
                    self.postgres_port,
                    self.postgres_db,
                ),
            )
        return self


async def provision_admin(username: str, email: Optional[str], password: str) -> bool:
    username = username.strip()
    if not username:
        raise ValueError("INITIAL_ADMIN_USERNAME must not be empty.")
    if len(password) < 12:
        raise ValueError("INITIAL_ADMIN_PASSWORD must contain at least 12 characters.")

    migration_url = BootstrapSettings().migration_database_url
    if migration_url is None:
        raise RuntimeError("MIGRATION_DATABASE_URL is required for initial administrator provisioning.")
    database = AsyncDatabase.create(migration_url)
    auth = Auth(db=database)

    conditions = [User.username == username]
    if email:
        conditions.append(User.email == email)
    try:
        if database.engine.dialect.name == "postgresql":
            await database.async_execute(text("SELECT set_config('app.user_role', 'super_admin', true)"))
        existing_user = await database.async_scalar(select(User).where(or_(*conditions)))
        if existing_user is not None:
            same_identity = existing_user.username == username and (email is None or existing_user.email == email)
            if same_identity and existing_user.role in {UserRole.ADMIN, UserRole.SUPER_ADMIN}:
                return False
            raise ValueError("The configured admin username or email belongs to another account; " "no account was changed.")

        user = User(
            username=username,
            email=email,
            password=auth.get_password_hash(password),
            is_active=True,
            role=UserRole.SUPER_ADMIN,
        )
        database.add(user)
        await database.async_commit()
        return True
    finally:
        await database.async_close()


async def run() -> bool:
    settings = BootstrapSettings()
    password = settings.initial_admin_password.get_secret_value() if settings.initial_admin_password is not None else ""
    return await provision_admin(
        username=settings.initial_admin_username,
        email=str(settings.initial_admin_email) if settings.initial_admin_email is not None else None,
        password=password,
    )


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
