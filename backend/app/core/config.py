from typing import List, Optional

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


def normalize_postgres_url(value: Optional[str]) -> Optional[str]:
    if not value:
        return value

    url = make_url(value)
    if url.drivername in {"postgres", "postgresql"}:
        url = url.set(drivername="postgresql+asyncpg")
    if url.drivername == "postgresql+asyncpg":
        query = dict(url.query)
        sslmode = query.pop("sslmode", None)
        query.pop("channel_binding", None)
        if sslmode:
            query.setdefault("ssl", sslmode)
        url = url.set(query=query)
    return url.render_as_string(hide_password=False)


class Settings(BaseSettings):
    app_env: str = "development"
    database_url: str = "postgresql+asyncpg://hostel_manager_app:hostel_manager_app_dev_only@localhost:5432/hostel_manager"
    migration_database_url: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("MIGRATION_DATABASE_URL", "DATABASE_URL_UNPOOLED"),
    )
    cors_origins: List[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    auth_token_ttl_seconds: int = Field(default=60 * 60 * 24 * 3, gt=0)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    @field_validator("database_url", "migration_database_url", mode="before")
    @classmethod
    def apply_normalize_postgres_url(cls, value: Optional[str]) -> Optional[str]:
        return normalize_postgres_url(value)


settings = Settings()
