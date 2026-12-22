from pathlib import Path
from runpy import run_path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, text


def test_upgrade_hashes_existing_tokens_and_downgrade_revokes_them():
    migration_path = Path(__file__).resolve().parents[2] / "alembic" / "versions" / "20261222_0004_hash_auth_tokens.py"
    migration = run_path(str(migration_path))
    raw_token = "existing-random-token"

    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE auth_token "
                "(id INTEGER PRIMARY KEY, token VARCHAR(48) NOT NULL, data TEXT NOT NULL)"
            )
        )
        connection.execute(
            text("INSERT INTO auth_token (id, token, data) VALUES (1, :token, '{}')"),
            {"token": raw_token},
        )

        with Operations.context(MigrationContext.configure(connection)):
            migration["upgrade"]()

        stored_token = connection.execute(text("SELECT token FROM auth_token WHERE id = 1")).scalar_one()
        assert stored_token == migration["_token_digest"](raw_token)
        assert stored_token != raw_token

        with Operations.context(MigrationContext.configure(connection)):
            migration["downgrade"]()

        assert connection.execute(text("SELECT COUNT(*) FROM auth_token")).scalar_one() == 0
