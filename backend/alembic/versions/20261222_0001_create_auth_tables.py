"""Create authentication tables.

Revision ID: 20261222_0001
Revises:
Create Date: 2026-12-22

"""
from typing import Optional, Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "20261222_0001"
down_revision: Union[str, None] = None
branch_labels: Optional[Sequence[str]] = None
depends_on: Optional[Sequence[str]] = None


def upgrade() -> None:
    op.create_table(
        "auth_user",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("create_time", sa.DateTime(), nullable=False),
        sa.Column("update_time", sa.DateTime(), server_default=sa.func.now(), nullable=True),
        sa.Column("delete_time", sa.DateTime(), nullable=True),
        sa.Column("username", sa.String(length=32), nullable=False),
        sa.Column("password", sa.String(length=128), nullable=False),
        sa.Column("email", sa.String(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("nickname", sa.String(length=40), nullable=True),
        sa.Column("avatar", sa.String(length=255), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_auth_user_create_time"), "auth_user", ["create_time"], unique=False)
    op.create_index(op.f("ix_auth_user_email"), "auth_user", ["email"], unique=False)
    op.create_index(op.f("ix_auth_user_update_time"), "auth_user", ["update_time"], unique=False)
    op.create_index(op.f("ix_auth_user_username"), "auth_user", ["username"], unique=True)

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
    op.create_index(op.f("ix_auth_login_history_create_time"), "auth_login_history", ["create_time"], unique=False)

    op.create_table(
        "auth_token",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("create_time", sa.DateTime(), nullable=False),
        sa.Column("token", sa.String(length=48), nullable=False),
        sa.Column("data", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_auth_token_create_time"), "auth_token", ["create_time"], unique=False)
    op.create_index(op.f("ix_auth_token_token"), "auth_token", ["token"], unique=True)


def downgrade() -> None:
    op.drop_index(op.f("ix_auth_token_token"), table_name="auth_token")
    op.drop_index(op.f("ix_auth_token_create_time"), table_name="auth_token")
    op.drop_table("auth_token")
    op.drop_index(op.f("ix_auth_login_history_create_time"), table_name="auth_login_history")
    op.drop_table("auth_login_history")
    op.drop_table("auth_casbin_rule")
    op.drop_index(op.f("ix_auth_role_key"), table_name="auth_role")
    op.drop_index(op.f("ix_auth_role_update_time"), table_name="auth_role")
    op.drop_index(op.f("ix_auth_role_create_time"), table_name="auth_role")
    op.drop_table("auth_role")
    op.drop_index(op.f("ix_auth_user_username"), table_name="auth_user")
    op.drop_index(op.f("ix_auth_user_update_time"), table_name="auth_user")
    op.drop_index(op.f("ix_auth_user_email"), table_name="auth_user")
    op.drop_index(op.f("ix_auth_user_create_time"), table_name="auth_user")
    op.drop_table("auth_user")
