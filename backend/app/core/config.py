from __future__ import annotations

import json
import os
from pathlib import Path
from typing import List, Optional, Tuple

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url

BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_ROOT.parent
LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


def discover_env_files(app_env: Optional[str] = None) -> Tuple[str, ...]:
    """Load class-based settings from backend, then repository env files.

    Root `.env.local` is reserved for the Neon CLI and is never loaded here.
    """
    env_name = (app_env or os.getenv("APP_ENV") or "development").strip().lower()
    overlay = {
        "production": ".env.production",
        "prod": ".env.production",
        "staging": ".env.staging",
        "development": ".env.development",
        "dev": ".env.development",
        "local": ".env.development",
    }.get(env_name, ".env.development")
    found: list[str] = []
    for root in (BACKEND_ROOT, REPO_ROOT):
        for name in (".env", overlay):
            path = root / name
            if path.is_file():
                found.append(str(path))
    return tuple(found)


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
    elif url.drivername != "postgresql+asyncpg":
        raise ValueError(
            "Database URLs must use PostgreSQL (postgresql:// or postgresql+asyncpg://); "
            "an HTTP Neon Data API endpoint is not a PostgreSQL connection URL."
        )
    return url.render_as_string(hide_password=False)


def build_postgres_url(
    username: str,
    password: str,
    host: str,
    port: int,
    database: str,
) -> str:
    url = URL.create(
        drivername="postgresql+asyncpg",
        username=username,
        password=password,
        host=host,
        port=port,
        database=database,
    )
    normalized = normalize_postgres_url(url.render_as_string(hide_password=False))
    if normalized is None:
        raise ValueError("A PostgreSQL URL could not be constructed from the configured parts.")
    return normalized


def rewrite_loopback_host(value: str, host: str, port: Optional[int] = None) -> str:
    url = make_url(value)
    if url.host in LOOPBACK_HOSTS and host and host not in LOOPBACK_HOSTS:
        url = url.set(host=host, port=port or url.port)
    rendered = url.render_as_string(hide_password=False)
    return normalize_postgres_url(rendered) or rendered


class Settings(BaseSettings):
    app_env: str = "development"
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "hostel_manager"
    postgres_user: Optional[str] = None
    postgres_password: Optional[str] = None
    app_db_user: str = "hostel_manager_app"
    app_db_password: str = "hostel_manager_app_dev_only"
    database_url: str = ""
    migration_database_url: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("MIGRATION_DATABASE_URL", "DATABASE_URL_UNPOOLED"),
    )
    cors_origins: List[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    auth_token_ttl_seconds: int = Field(default=60 * 60 * 24 * 3, gt=0)

    model_config = SettingsConfigDict(
        env_file=discover_env_files(),
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                if not isinstance(parsed, list):
                    raise ValueError("CORS_ORIGINS JSON must be a list of origins.")
                return parsed
            return [item.strip() for item in stripped.split(",") if item.strip()]
        return value

    @field_validator("database_url", "migration_database_url", mode="before")
    @classmethod
    def apply_normalize_postgres_url(cls, value: Optional[str]) -> Optional[str]:
        return normalize_postgres_url(value)

    @model_validator(mode="after")
    def apply_runtime_database_host(self) -> "Settings":
        if self.database_url:
            database_url = rewrite_loopback_host(self.database_url, self.postgres_host, self.postgres_port)
        else:
            if self.app_env.strip().lower() in {"prod", "production"}:
                raise ValueError("DATABASE_URL is required when APP_ENV is production.")
            database_url = build_postgres_url(
                self.app_db_user,
                self.app_db_password,
                self.postgres_host,
                self.postgres_port,
                self.postgres_db,
            )
        object.__setattr__(self, "database_url", database_url)

        migration_url = self.migration_database_url
        if not migration_url and self.postgres_user and self.postgres_password:
            migration_url = build_postgres_url(
                self.postgres_user,
                self.postgres_password,
                self.postgres_host,
                self.postgres_port,
                self.postgres_db,
            )
        elif migration_url:
            migration_url = rewrite_loopback_host(migration_url, self.postgres_host, self.postgres_port)
        object.__setattr__(self, "migration_database_url", migration_url)
        return self


settings = Settings()
