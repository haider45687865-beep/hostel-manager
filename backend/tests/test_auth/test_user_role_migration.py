from pathlib import Path
from runpy import run_path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError


MIGRATION_PATH = (
    Path(__file__).resolve().parents[2]
    / "alembic"
    / "versions"
    / "20261223_0005_store_role_on_user.py"
)


def _create_legacy_schema(connection) -> None:
    connection.execute(
        text(
            "CREATE TABLE auth_role ("
            "id INTEGER PRIMARY KEY, create_time DATETIME NOT NULL, "
            "update_time DATETIME, delete_time DATETIME, key VARCHAR(40) NOT NULL, "
            "name VARCHAR(40) NOT NULL, \"desc\" VARCHAR(400) NOT NULL)"
        )
    )
    connection.execute(
        text(
            "CREATE TABLE auth_user ("
            "id INTEGER PRIMARY KEY, role_id INTEGER, "
            "CONSTRAINT fk_auth_user_role_id_auth_role "
            "FOREIGN KEY(role_id) REFERENCES auth_role(id))"
        )
    )
    connection.execute(text("CREATE INDEX ix_auth_user_role_id ON auth_user(role_id)"))
    connection.execute(text("CREATE INDEX ix_auth_role_create_time ON auth_role(create_time)"))
    connection.execute(text("CREATE UNIQUE INDEX ix_auth_role_key ON auth_role(key)"))
    connection.execute(text("CREATE INDEX ix_auth_role_update_time ON auth_role(update_time)"))
    connection.execute(
        text(
            "INSERT INTO auth_role (id, create_time, key, name, \"desc\") VALUES "
            "(1, CURRENT_TIMESTAMP, 'admin', 'Admin', ''), "
            "(2, CURRENT_TIMESTAMP, 'manager', 'Manager', ''), "
            "(3, CURRENT_TIMESTAMP, 'student', 'Student', ''), "
            "(4, CURRENT_TIMESTAMP, 'parent_guardian', 'Parent', '')"
        )
    )
    connection.execute(
        text(
            "INSERT INTO auth_user (id, role_id) VALUES "
            "(1, 1), (2, 2), (3, 3), (4, 4), (5, NULL)"
        )
    )


def test_upgrade_moves_roles_to_users_and_downgrade_restores_legacy_schema():
    migration = run_path(str(MIGRATION_PATH))
    engine = create_engine("sqlite://")

    with engine.begin() as connection:
        _create_legacy_schema(connection)
        with Operations.context(MigrationContext.configure(connection)):
            migration["upgrade"]()

        assert "auth_role" not in inspect(connection).get_table_names()
        assert {
            user_id: role
            for user_id, role in connection.execute(text("SELECT id, role FROM auth_user"))
        } == {
            1: "admin",
            2: "manager",
            3: "student",
            4: "parent_guardian",
            5: "student",
        }

        connection.execute(text("UPDATE auth_user SET role = 'super_admin' WHERE id = 1"))
        connection.execute(text("UPDATE auth_user SET role = 'admin' WHERE id = 1"))

        with pytest.raises(IntegrityError):
            connection.execute(text("UPDATE auth_user SET role = 'custom_role' WHERE id = 1"))

        with Operations.context(MigrationContext.configure(connection)):
            migration["downgrade"]()

        assert "auth_role" in inspect(connection).get_table_names()
        assert {
            user_id: role
            for user_id, role in connection.execute(
                text("SELECT auth_user.id, auth_role.key FROM auth_user JOIN auth_role ON auth_user.role_id = auth_role.id")
            )
        } == {
            1: "admin",
            2: "manager",
            3: "student",
            4: "parent_guardian",
            5: "student",
        }


def test_upgrade_rejects_assigned_unsupported_role_before_schema_changes():
    migration = run_path(str(MIGRATION_PATH))
    engine = create_engine("sqlite://")

    with engine.begin() as connection:
        _create_legacy_schema(connection)
        connection.execute(
            text(
                "INSERT INTO auth_role (id, create_time, key, name, \"desc\") "
                "VALUES (5, CURRENT_TIMESTAMP, 'custom_role', 'Custom', '')"
            )
        )
        connection.execute(text("INSERT INTO auth_user (id, role_id) VALUES (6, 5)"))

        with Operations.context(MigrationContext.configure(connection)):
            with pytest.raises(RuntimeError, match="outside the supported catalog"):
                migration["upgrade"]()

        assert "auth_role" in inspect(connection).get_table_names()
        assert "role" not in {column["name"] for column in inspect(connection).get_columns("auth_user")}


def test_downgrade_refuses_super_admin_users():
    migration = run_path(str(MIGRATION_PATH))
    engine = create_engine("sqlite://")

    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE auth_user (id INTEGER PRIMARY KEY, role VARCHAR(32))"))
        connection.execute(text("INSERT INTO auth_user (id, role) VALUES (1, 'super_admin')"))
        with Operations.context(MigrationContext.configure(connection)):
            with pytest.raises(RuntimeError, match="super_admin"):
                migration["downgrade"]()
