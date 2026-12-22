"""Seed the hostel portal role catalog.

Revision ID: 20261222_0002
Revises: 20261222_0001
Create Date: 2026-12-22
"""
from datetime import datetime
from typing import Optional, Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "20261222_0002"
down_revision: Union[str, None] = "20261222_0001"
branch_labels: Optional[Sequence[str]] = None
depends_on: Optional[Sequence[str]] = None


def upgrade() -> None:
    created_at = datetime.now()
    roles = sa.table(
        "auth_role",
        sa.column("create_time", sa.DateTime()),
        sa.column("key", sa.String(length=40)),
        sa.column("name", sa.String(length=40)),
        sa.column("desc", sa.String(length=400)),
    )
    op.bulk_insert(
        roles,
        [
            {
                "create_time": created_at,
                "key": "admin",
                "name": "Administrator",
                "desc": "Hostel-wide administration",
            },
            {
                "create_time": created_at,
                "key": "manager",
                "name": "Manager",
                "desc": "Hostel operations management",
            },
            {
                "create_time": created_at,
                "key": "student",
                "name": "Student",
                "desc": "Student resident portal",
            },
            {
                "create_time": created_at,
                "key": "parent_guardian",
                "name": "Parent / Guardian",
                "desc": "Parent or guardian portal",
            },
        ],
    )


def downgrade() -> None:
    roles = sa.table("auth_role", sa.column("key", sa.String(length=40)))
    op.execute(roles.delete().where(roles.c.key.in_(("admin", "manager", "student", "parent_guardian"))))
