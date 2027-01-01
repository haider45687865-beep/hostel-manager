import pytest
from pydantic import ValidationError
from sqlalchemy.engine import make_url

from app.core.config import Settings, normalize_postgres_url
from scripts.create_initial_admin import BootstrapSettings


def test_neon_urls_are_normalized_for_asyncpg():
    settings = Settings(
        _env_file=None,
        database_url="postgresql://runtime:secret@ep-pooler.example.net/neondb?sslmode=require&channel_binding=require",
        migration_database_url="postgresql://owner:secret@ep.example.net/neondb?sslmode=require&channel_binding=require",
    )

    runtime_url = make_url(settings.database_url)
    migration_url = make_url(settings.migration_database_url)

    assert runtime_url.drivername == "postgresql+asyncpg"
    assert runtime_url.host == "ep-pooler.example.net"
    assert runtime_url.query == {"ssl": "require"}
    assert migration_url.drivername == "postgresql+asyncpg"
    assert migration_url.host == "ep.example.net"
    assert migration_url.query == {"ssl": "require"}


def test_neon_unpooled_variable_is_accepted_for_migrations(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://runtime:secret@ep-pooler.example.net/neondb")
    monkeypatch.setenv("DATABASE_URL_UNPOOLED", "postgresql://owner:secret@ep.example.net/neondb?sslmode=require")

    settings = Settings(_env_file=None)

    assert make_url(settings.migration_database_url).host == "ep.example.net"


def test_asyncpg_ssl_require_url_is_preserved():
    normalized = normalize_postgres_url(
        "postgresql+asyncpg://neondb_owner:secret@ep.example.net/neondb?ssl=require"
    )

    assert make_url(normalized).drivername == "postgresql+asyncpg"
    assert make_url(normalized).query == {"ssl": "require"}


def test_admin_bootstrap_accepts_neon_asyncpg_ssl_require_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL_UNPOOLED", raising=False)
    monkeypatch.setenv(
        "MIGRATION_DATABASE_URL",
        "postgresql+asyncpg://neondb_owner:secret@ep.example.net/neondb?ssl=require",
    )

    settings = BootstrapSettings(_env_file=None)

    assert make_url(settings.migration_database_url).drivername == "postgresql+asyncpg"
    assert make_url(settings.migration_database_url).query == {"ssl": "require"}


def test_loopback_database_url_is_rewritten_for_compose_host():
    settings = Settings(
        _env_file=None,
        postgres_host="db",
        postgres_port=5432,
        database_url="postgresql+asyncpg://hostel_manager_app:hostel_manager_app_dev_only@localhost:5432/hostel_manager",
        migration_database_url="postgresql+asyncpg://hostel_manager:hostel_manager_dev_only@127.0.0.1:5432/hostel_manager",
    )

    assert make_url(settings.database_url).host == "db"
    assert make_url(settings.migration_database_url).host == "db"


def test_compose_runtime_url_encodes_credentials_from_components():
    settings = Settings(
        _env_file=None,
        app_db_user="runtime-user",
        app_db_password="password@with:/reserved#chars%",
        postgres_host="db",
        postgres_db="hostel_manager",
    )

    url = make_url(settings.database_url)
    assert url.host == "db"
    assert url.username == "runtime-user"
    assert url.password == "password@with:/reserved#chars%"
    assert url.database == "hostel_manager"


def test_neon_data_api_endpoint_is_rejected_as_database_url():
    with pytest.raises(ValidationError, match="HTTP Neon Data API endpoint"):
        Settings(_env_file=None, database_url="https://example.neon.tech/neondb/rest/v1")


def test_bootstrap_builds_migration_url_from_compose_credentials():
    settings = BootstrapSettings(
        _env_file=None,
        postgres_host="db",
        postgres_user="hostel_manager",
        postgres_password="password@with:/reserved#chars%",
    )

    url = make_url(settings.migration_database_url)
    assert url.host == "db"
    assert url.password == "password@with:/reserved#chars%"


def test_cors_origins_accept_json_and_csv():
    json_settings = Settings(_env_file=None, cors_origins='["https://app.example","http://localhost:3000"]')
    csv_settings = Settings(_env_file=None, cors_origins="https://app.example, http://localhost:3000")

    assert json_settings.cors_origins == ["https://app.example", "http://localhost:3000"]
    assert csv_settings.cors_origins == ["https://app.example", "http://localhost:3000"]


def test_admin_bootstrap_accepts_neon_unpooled_variable(monkeypatch):
    monkeypatch.delenv("MIGRATION_DATABASE_URL", raising=False)
    monkeypatch.setenv(
        "DATABASE_URL_UNPOOLED",
        "postgresql://owner:secret@ep.example.net/neondb?sslmode=require",
    )

    settings = BootstrapSettings(_env_file=None)

    assert make_url(settings.migration_database_url).host == "ep.example.net"
    assert make_url(settings.migration_database_url).query == {"ssl": "require"}
