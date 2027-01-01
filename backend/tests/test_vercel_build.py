import subprocess

import pytest

from scripts import vercel_build


def test_vercel_preview_build_skips_migrations(monkeypatch):
    monkeypatch.setenv("VERCEL_ENV", "preview")
    monkeypatch.setenv("MIGRATION_DATABASE_URL", "postgresql://migration@example.test/db")
    monkeypatch.setattr(
        vercel_build.subprocess,
        "run",
        lambda *args, **kwargs: pytest.fail("Preview builds must not run production migrations."),
    )

    vercel_build.main()


def test_vercel_production_build_requires_migration_url(monkeypatch):
    monkeypatch.setenv("VERCEL_ENV", "production")
    monkeypatch.delenv("MIGRATION_DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL_UNPOOLED", raising=False)

    with pytest.raises(RuntimeError, match="MIGRATION_DATABASE_URL"):
        vercel_build.main()


def test_vercel_production_build_rejects_pooled_migration_url(monkeypatch):
    monkeypatch.setenv("VERCEL_ENV", "production")
    monkeypatch.setenv("MIGRATION_DATABASE_URL", "postgresql://migration@example-pooler.test/db")
    monkeypatch.setenv("DATABASE_URL", "postgresql://runtime@example-pooler.test/db")

    with pytest.raises(RuntimeError, match="direct, unpooled"):
        vercel_build.main()


def test_vercel_production_build_rejects_different_database(monkeypatch):
    monkeypatch.setenv("VERCEL_ENV", "production")
    monkeypatch.setenv("MIGRATION_DATABASE_URL", "postgresql://migration@production.test/db")
    monkeypatch.setenv("DATABASE_URL", "postgresql://runtime@staging-pooler.test/db")

    with pytest.raises(RuntimeError, match="same PostgreSQL database"):
        vercel_build.main()


@pytest.mark.parametrize("variable", ["MIGRATION_DATABASE_URL", "DATABASE_URL_UNPOOLED"])
def test_vercel_production_build_runs_alembic_upgrade(monkeypatch, variable):
    monkeypatch.setenv("VERCEL_ENV", "production")
    monkeypatch.setenv("DATABASE_URL", "postgresql://runtime@example-pooler.test/db")
    monkeypatch.setenv(variable, "postgresql://migration@example.test/db")
    calls = []

    def run(*args, **kwargs):
        calls.append((args, kwargs))

    monkeypatch.setattr(vercel_build.subprocess, "run", run)

    vercel_build.main()

    assert len(calls) == 1
    args, kwargs = calls[0]
    assert args[0][1:] == ["-m", "alembic", "upgrade", "head"]
    assert kwargs["check"] is True
    assert kwargs["cwd"] == vercel_build.Path(__file__).resolve().parents[1]
