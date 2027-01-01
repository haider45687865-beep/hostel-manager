import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy.engine import make_url


def main() -> None:
    if os.getenv("VERCEL_ENV") != "production":
        print("Skipping Alembic migrations outside a Vercel production build.")
        return

    migration_url = os.getenv("MIGRATION_DATABASE_URL") or os.getenv("DATABASE_URL_UNPOOLED")
    if not migration_url:
        raise RuntimeError(
            "Set MIGRATION_DATABASE_URL or DATABASE_URL_UNPOOLED in the Vercel Production environment."
        )
    if "-pooler" in (make_url(migration_url).host or ""):
        raise RuntimeError("Vercel production migrations require a direct, unpooled PostgreSQL URL.")

    runtime_url = os.getenv("DATABASE_URL")
    if not runtime_url:
        raise RuntimeError("Set DATABASE_URL in the Vercel Production environment.")
    runtime_database = make_url(runtime_url)
    migration_database = make_url(migration_url)
    runtime_host = (runtime_database.host or "").replace("-pooler.", ".", 1)
    migration_host = migration_database.host or ""
    if runtime_host != migration_host or runtime_database.database != migration_database.database:
        raise RuntimeError("DATABASE_URL and the migration URL must target the same PostgreSQL database.")

    os.environ["APP_ENV"] = "production"
    backend_root = Path(__file__).resolve().parents[1]
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        check=True,
        cwd=backend_root,
    )


if __name__ == "__main__":
    main()
