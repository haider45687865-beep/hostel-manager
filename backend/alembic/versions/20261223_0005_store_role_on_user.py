"""Store one validated role directly on each user.

Revision ID: 20261223_0005
Revises: 20261222_0004
Create Date: 2026-12-23
"""
from datetime import datetime
from typing import Optional, Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "20261223_0005"
down_revision: Union[str, None] = "20261222_0004"
branch_labels: Optional[Sequence[str]] = None
depends_on: Optional[Sequence[str]] = None

LEGACY_ROLE_VALUES = ("admin", "manager", "student", "parent_guardian")


def upgrade() -> None:
    connection = op.get_bind()
    users = connection.execute(
        sa.text(
            "SELECT auth_user.id, auth_user.role_id, auth_role.key "
            "FROM auth_user LEFT JOIN auth_role ON auth_user.role_id = auth_role.id"
        )
    ).all()
    user_roles: dict[int, str] = {}
    invalid_assignments = []

    for user_id, role_id, role_key in users:
        if role_id is None:
            user_roles[user_id] = "student"
        elif role_key not in LEGACY_ROLE_VALUES:
            invalid_assignments.append((user_id, role_key))
        else:
            user_roles[user_id] = role_key

    if invalid_assignments:
        details = ", ".join(f"user {user_id}: {role_key!r}" for user_id, role_key in invalid_assignments)
        raise RuntimeError(
            "Cannot migrate users with roles outside the supported catalog "
            f"({', '.join(LEGACY_ROLE_VALUES)}): {details}. Resolve these roles before retrying."
        )

    with op.batch_alter_table("auth_user") as batch_op:
        batch_op.add_column(sa.Column("role", sa.String(length=32), nullable=True))

    if user_roles:
        connection.execute(
            sa.text("UPDATE auth_user SET role = :role WHERE id = :user_id"),
            [{"role": role, "user_id": user_id} for user_id, role in user_roles.items()],
        )

    with op.batch_alter_table("auth_user") as batch_op:
        batch_op.alter_column(
            "role",
            existing_type=sa.String(length=32),
            nullable=False,
            server_default="student",
        )
        batch_op.create_check_constraint(
            "ck_auth_user_role_allowed",
            "role IN ('super_admin', 'admin', 'manager', 'student', 'parent_guardian')",
        )
        batch_op.drop_index("ix_auth_user_role_id")
        batch_op.drop_constraint("fk_auth_user_role_id_auth_role", type_="foreignkey")
        batch_op.drop_column("role_id")

    op.drop_index("ix_auth_role_create_time", table_name="auth_role")
    op.drop_index("ix_auth_role_key", table_name="auth_role")
    op.drop_index("ix_auth_role_update_time", table_name="auth_role")
    op.drop_table("auth_role")


def downgrade() -> None:
    connection = op.get_bind()
    elevated_users = connection.execute(
        sa.text("SELECT id FROM auth_user WHERE role = 'super_admin' ORDER BY id")
    ).scalars().all()
    if elevated_users:
        raise RuntimeError(
            "Cannot downgrade while users have the super_admin role. "
            f"Reassign auth_user ids first: {', '.join(map(str, elevated_users))}."
        )

    op.create_table(
        "auth_role",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("create_time", sa.DateTime(), nullable=False),
        sa.Column("update_time", sa.DateTime(), server_default=sa.func.now(), nullable=True),
        sa.Column("delete_time", sa.DateTime(), nullable=True),
        sa.Column("key", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=40), nullable=False),
        sa.Column("desc", sa.String(length=400), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_auth_role_create_time"), "auth_role", ["create_time"], unique=False)
    op.create_index(op.f("ix_auth_role_key"), "auth_role", ["key"], unique=True)
    op.create_index(op.f("ix_auth_role_update_time"), "auth_role", ["update_time"], unique=False)

    created_at = datetime.now()
    role_table = sa.table(
        "auth_role",
        sa.column("create_time", sa.DateTime()),
        sa.column("key", sa.String(length=40)),
        sa.column("name", sa.String(length=40)),
        sa.column("desc", sa.String(length=400)),
    )
    op.bulk_insert(
        role_table,
        [
            {
                "create_time": created_at,
                "key": role,
                "name": role.replace("_", " ").title(),
                "desc": f"{role.replace('_', ' ').title()} role",
            }
            for role in LEGACY_ROLE_VALUES
        ],
    )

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

    role_ids = {
        key: role_id
        for role_id, key in connection.execute(sa.text("SELECT id, key FROM auth_role"))
    }
    for user_id, role in connection.execute(sa.text("SELECT id, role FROM auth_user")):
        connection.execute(
            sa.text("UPDATE auth_user SET role_id = :role_id WHERE id = :user_id"),
            {"role_id": role_ids[role], "user_id": user_id},
        )

    with op.batch_alter_table("auth_user") as batch_op:
        batch_op.drop_constraint("ck_auth_user_role_allowed", type_="check")
        batch_op.drop_column("role")
