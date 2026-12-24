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


def test_admin_bootstrap_accepts_neon_unpooled_variable(monkeypatch):
    monkeypatch.delenv("MIGRATION_DATABASE_URL", raising=False)
    monkeypatch.setenv(
        "DATABASE_URL_UNPOOLED",
        "postgresql://owner:secret@ep.example.net/neondb?sslmode=require",
    )

    settings = BootstrapSettings(_env_file=None)

    assert make_url(settings.migration_database_url).host == "ep.example.net"
    assert make_url(settings.migration_database_url).query == {"ssl": "require"}
