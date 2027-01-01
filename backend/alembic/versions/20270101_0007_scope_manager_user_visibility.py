"""Scope manager account visibility to branches visible to the actor.

Revision ID: 20270101_0007
Revises: 20261223_0006
Create Date: 2027-01-01
"""
from typing import Optional, Sequence, Union

from alembic import op

revision: str = "20270101_0007"
down_revision: Union[str, None] = "20261223_0006"
branch_labels: Optional[Sequence[str]] = None
depends_on: Optional[Sequence[str]] = None


SUPER_ADMIN = "current_setting('app.user_role', true) = 'super_admin'"
USER_ID = "NULLIF(current_setting('app.user_id', true), '')::integer"


def _create_user_read_policy(include_visible_managers: bool) -> None:
    manager_clause = (
        f"""
        OR EXISTS (
            SELECT 1 FROM hostel_branch AS scoped_branch
            WHERE scoped_branch.manager_user_id = auth_user.id
        )
        """
        if include_visible_managers
        else ""
    )
    op.execute(
        f"""
        CREATE POLICY auth_user_read ON auth_user FOR SELECT USING (
            {SUPER_ADMIN}
            OR auth_user.id = {USER_ID}
            OR auth_user.username = NULLIF(current_setting('app.login_username', true), '')
            OR EXISTS (
                SELECT 1 FROM hostel_student_profile AS scoped_student
                WHERE scoped_student.user_id = auth_user.id
            )
            OR EXISTS (
                SELECT 1 FROM hostel_guardian_student AS scoped_guardian
                WHERE scoped_guardian.guardian_user_id = auth_user.id
            )
            {manager_clause}
        )
        """
    )


def upgrade() -> None:
    op.execute("DROP POLICY IF EXISTS auth_user_read ON auth_user")
    _create_user_read_policy(include_visible_managers=True)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS auth_user_read ON auth_user")
    _create_user_read_policy(include_visible_managers=False)
