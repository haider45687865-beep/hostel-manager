"""Replace Casbin user-role mappings with a user role foreign key.

Revision ID: 20261222_0003
Revises: 20261222_0002
Create Date: 2026-12-22
"""
from typing import Optional, Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "20261222_0003"
down_revision: Union[str, None] = "20261222_0002"
branch_labels: Optional[Sequence[str]] = None
depends_on: Optional[Sequence[str]] = None


def _legacy_role_assignments(connection) -> dict[int, int]:
    users = {
        username: user_id
        for user_id, username in connection.execute(sa.text("SELECT id, username FROM auth_user"))
    }
    roles = {
        key: role_id
        for role_id, key in connection.execute(sa.text("SELECT id, key FROM auth_role"))
    }
    assignments: dict[int, set[int]] = {}

    for subject, role in connection.execute(
        sa.text("SELECT DISTINCT v0, v1 FROM auth_casbin_rule WHERE ptype = 'g'")
    ):
        if not subject.startswith("u:") or not role.startswith("r:"):
            continue

        user_id = users.get(subject[2:])
        if user_id is None:
            continue

        role_key = role[2:]
        if role_key == "root":
            role_key = "admin"
        role_id = roles.get(role_key)
        if role_id is None:
            raise RuntimeError(
                f"Cannot migrate role {role_key!r} assigned to user {subject[2:]!r}: "
                "the role is missing from auth_role."
            )
        assignments.setdefault(user_id, set()).add(role_id)

    conflicts = [user_id for user_id, role_ids in assignments.items() if len(role_ids) > 1]
    if conflicts:
        raise RuntimeError(
            "Cannot migrate users with multiple Casbin roles to the single-role schema. "
            f"Resolve role assignments for auth_user ids: {', '.join(map(str, conflicts))}."
        )

    return {user_id: next(iter(role_ids)) for user_id, role_ids in assignments.items()}


def upgrade() -> None:
    connection = op.get_bind()
    assignments = _legacy_role_assignments(connection)

    with op.batch_alter_table("auth_user") as batch_op:
        batch_op.add_column(sa.Column("role_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_auth_user_role_id_auth_role",
            "auth_role",
            ["role_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_index("ix_auth_user_role_id", ["role_id"], unique=False)

    for user_id, role_id in assignments.items():
        connection.execute(
            sa.text("UPDATE auth_user SET role_id = :role_id WHERE id = :user_id"),
            {"role_id": role_id, "user_id": user_id},
        )

    op.drop_table("auth_casbin_rule")
    op.drop_index("ix_auth_login_history_create_time", table_name="auth_login_history")
    op.drop_table("auth_login_history")


def downgrade() -> None:
    op.create_table(
        "auth_casbin_rule",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("ptype", sa.String(), nullable=False),
        sa.Column("v0", sa.String(), nullable=False),
        sa.Column("v1", sa.String(), nullable=False),
        sa.Column("v2", sa.String(), nullable=True),
        sa.Column("v3", sa.String(), nullable=True),
        sa.Column("v4", sa.String(), nullable=True),
        sa.Column("v5", sa.String(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "auth_login_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("create_time", sa.DateTime(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("login_name", sa.String(length=20), nullable=False),
        sa.Column("ip", sa.String(length=20), nullable=False),
        sa.Column("ip_info", sa.String(length=255), nullable=False),
        sa.Column("client", sa.String(length=20), nullable=False),
        sa.Column("user_agent", sa.String(length=400), nullable=False),
        sa.Column("login_type", sa.String(length=20), nullable=False),
        sa.Column("login_status", sa.String(length=20), nullable=False),
        sa.Column("forwarded_for", sa.String(length=60), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_auth_login_history_create_time",
        "auth_login_history",
        ["create_time"],
        unique=False,
    )

    connection = op.get_bind()
    for username, role_key in connection.execute(
        sa.text(
            "SELECT auth_user.username, auth_role.key "
            "FROM auth_user JOIN auth_role ON auth_user.role_id = auth_role.id"
        )
    ):
        connection.execute(
            sa.text(
                "INSERT INTO auth_casbin_rule (ptype, v0, v1) "
                "VALUES ('g', :subject, :role)"
            ),
            {"subject": f"u:{username}", "role": f"r:{role_key}"},
        )

    with op.batch_alter_table("auth_user") as batch_op:
        batch_op.drop_index("ix_auth_user_role_id")
        batch_op.drop_constraint("fk_auth_user_role_id_auth_role", type_="foreignkey")
        batch_op.drop_column("role_id")
