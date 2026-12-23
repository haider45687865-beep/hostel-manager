"""Add hostel tenancy, rooms, student links, attendance, and RLS.

Revision ID: 20261223_0006
Revises: 20261223_0005
Create Date: 2026-12-23
"""
from typing import Optional, Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "20261223_0006"
down_revision: Union[str, None] = "20261223_0005"
branch_labels: Optional[Sequence[str]] = None
depends_on: Optional[Sequence[str]] = None


USER_ID = "NULLIF(current_setting('app.user_id', true), '')::integer"
SUPER_ADMIN = "current_setting('app.user_role', true) = 'super_admin'"
HOSTEL_OWNER = f"owner_user_id = {USER_ID}"
BRANCH_STAFF = f"""
    {SUPER_ADMIN}
    OR EXISTS (
        SELECT 1
        FROM hostel_branch AS scoped_branch
        WHERE scoped_branch.id = {{branch_id}}
          AND scoped_branch.manager_user_id = {USER_ID}
    )
    OR EXISTS (
        SELECT 1
        FROM hostel_branch AS scoped_branch
        JOIN hostel AS scoped_hostel ON scoped_hostel.id = scoped_branch.hostel_id
        WHERE scoped_branch.id = {{branch_id}}
          AND scoped_hostel.owner_user_id = {USER_ID}
    )
"""


def _create_table(name: str, *columns: sa.Column, constraints=()) -> None:
    op.create_table(name, *columns, *constraints)


def _enable_rls() -> None:
    hostel_read = f"{SUPER_ADMIN} OR {HOSTEL_OWNER}"
    hostel_write = f"{SUPER_ADMIN} OR {HOSTEL_OWNER}"
    branch_read = f"""
        {SUPER_ADMIN}
        OR hostel_branch.manager_user_id = {USER_ID}
        OR EXISTS (
            SELECT 1 FROM hostel AS scoped_hostel
            WHERE scoped_hostel.id = hostel_branch.hostel_id
              AND scoped_hostel.owner_user_id = {USER_ID}
        )
    """
    branch_write = f"""
        {SUPER_ADMIN}
        OR EXISTS (
            SELECT 1 FROM hostel AS scoped_hostel
            WHERE scoped_hostel.id = hostel_branch.hostel_id
              AND scoped_hostel.owner_user_id = {USER_ID}
        )
    """

    op.execute(f"ALTER TABLE hostel ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE hostel FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY hostel_read ON hostel FOR SELECT USING ({hostel_read})")
    op.execute("CREATE POLICY hostel_create ON hostel FOR INSERT WITH CHECK (current_setting('app.user_role', true) = 'super_admin')")
    op.execute(f"CREATE POLICY hostel_update ON hostel FOR UPDATE USING ({hostel_write}) WITH CHECK ({hostel_write})")
    op.execute("CREATE POLICY hostel_delete ON hostel FOR DELETE USING (current_setting('app.user_role', true) = 'super_admin')")

    op.execute("ALTER TABLE hostel_branch ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE hostel_branch FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY branch_read ON hostel_branch FOR SELECT USING ({branch_read})")
    op.execute(f"CREATE POLICY branch_create ON hostel_branch FOR INSERT WITH CHECK ({branch_write})")
    op.execute(f"CREATE POLICY branch_update ON hostel_branch FOR UPDATE USING ({branch_write}) WITH CHECK ({branch_write})")
    op.execute(f"CREATE POLICY branch_delete ON hostel_branch FOR DELETE USING ({branch_write})")

    for table in ("hostel_room", "hostel_bed", "hostel_student_profile", "hostel_guardian_student"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")

    room_staff = BRANCH_STAFF.format(branch_id="hostel_room.branch_id")
    room_read = f"""
        {room_staff}
        OR EXISTS (
            SELECT 1 FROM hostel_bed AS scoped_bed
            WHERE scoped_bed.room_id = hostel_room.id
              AND (
                  scoped_bed.student_user_id = {USER_ID}
                  OR EXISTS (
                      SELECT 1 FROM hostel_guardian_student AS scoped_guardian
                      WHERE scoped_guardian.student_user_id = scoped_bed.student_user_id
                        AND scoped_guardian.guardian_user_id = {USER_ID}
                  )
              )
        )
    """
    op.execute(f"CREATE POLICY room_read ON hostel_room FOR SELECT USING ({room_read})")
    op.execute(
        f"CREATE POLICY room_manage ON hostel_room FOR ALL "
        f"USING ({room_staff}) WITH CHECK ({room_staff})"
    )

    bed_staff = BRANCH_STAFF.format(branch_id="hostel_bed.branch_id")
    bed_read = f"""
        {bed_staff}
        OR hostel_bed.student_user_id = {USER_ID}
        OR EXISTS (
            SELECT 1 FROM hostel_guardian_student AS scoped_guardian
            WHERE scoped_guardian.student_user_id = hostel_bed.student_user_id
              AND scoped_guardian.guardian_user_id = {USER_ID}
        )
    """
    op.execute(f"CREATE POLICY bed_read ON hostel_bed FOR SELECT USING ({bed_read})")
    op.execute(
        f"CREATE POLICY bed_manage ON hostel_bed FOR ALL "
        f"USING ({bed_staff}) WITH CHECK ({bed_staff})"
    )

    student_staff = BRANCH_STAFF.format(branch_id="hostel_student_profile.branch_id")
    student_read = f"""
        {student_staff}
        OR hostel_student_profile.user_id = {USER_ID}
        OR EXISTS (
            SELECT 1 FROM hostel_guardian_student AS scoped_guardian
            WHERE scoped_guardian.student_user_id = hostel_student_profile.user_id
              AND scoped_guardian.guardian_user_id = {USER_ID}
        )
    """
    op.execute(f"CREATE POLICY student_profile_read ON hostel_student_profile FOR SELECT USING ({student_read})")
    op.execute(
        f"CREATE POLICY student_profile_manage ON hostel_student_profile FOR ALL "
        f"USING ({student_staff}) WITH CHECK ({student_staff})"
    )

    guardian_staff = BRANCH_STAFF.format(branch_id="hostel_guardian_student.branch_id")
    guardian_read = (
        f"{guardian_staff} OR hostel_guardian_student.guardian_user_id = {USER_ID}"
    )
    op.execute(f"CREATE POLICY guardian_link_read ON hostel_guardian_student FOR SELECT USING ({guardian_read})")
    op.execute(
        f"CREATE POLICY guardian_link_manage ON hostel_guardian_student FOR ALL "
        f"USING ({guardian_staff}) WITH CHECK ({guardian_staff})"
    )

    attendance_read = f"""
        {BRANCH_STAFF.format(branch_id="hostel_attendance.branch_id")}
        OR hostel_attendance.student_user_id = {USER_ID}
        OR EXISTS (
            SELECT 1 FROM hostel_guardian_student AS scoped_guardian
            WHERE scoped_guardian.student_user_id = hostel_attendance.student_user_id
              AND scoped_guardian.guardian_user_id = {USER_ID}
        )
    """
    attendance_staff = BRANCH_STAFF.format(branch_id="hostel_attendance.branch_id")
    op.execute(f"ALTER TABLE hostel_attendance ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE hostel_attendance FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY attendance_read ON hostel_attendance FOR SELECT USING ({attendance_read})")
    op.execute(
        f"CREATE POLICY attendance_create ON hostel_attendance FOR INSERT WITH CHECK ({attendance_staff})"
    )
    op.execute(
        f"CREATE POLICY attendance_update ON hostel_attendance FOR UPDATE "
        f"USING ({attendance_staff}) WITH CHECK ({attendance_staff})"
    )

    audit_staff = BRANCH_STAFF.format(branch_id="hostel_attendance_audit.branch_id")
    op.execute("ALTER TABLE hostel_attendance_audit ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE hostel_attendance_audit FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY attendance_audit_read ON hostel_attendance_audit "
        f"FOR SELECT USING ({audit_staff})"
    )
    op.execute(
        f"CREATE POLICY attendance_audit_create ON hostel_attendance_audit "
        f"FOR INSERT WITH CHECK ({audit_staff})"
    )

    user_read = f"""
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
    """
    user_create = f"""
        {SUPER_ADMIN}
        OR (
            current_setting('app.user_role', true) = 'admin'
            AND role IN ('manager', 'student', 'parent_guardian')
        )
        OR (
            current_setting('app.user_role', true) = 'manager'
            AND role IN ('student', 'parent_guardian')
        )
    """
    user_update = f"""
        {SUPER_ADMIN}
        OR (
            auth_user.id = {USER_ID}
            AND auth_user.role = current_setting('app.user_role', true)
        )
    """
    op.execute("ALTER TABLE auth_user ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE auth_user FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY auth_user_read ON auth_user FOR SELECT USING ({user_read})")
    op.execute(f"CREATE POLICY auth_user_create ON auth_user FOR INSERT WITH CHECK ({user_create})")
    op.execute(f"CREATE POLICY auth_user_update ON auth_user FOR UPDATE USING ({user_update}) WITH CHECK ({user_update})")
    op.execute(f"CREATE POLICY auth_user_delete ON auth_user FOR DELETE USING ({SUPER_ADMIN})")

def upgrade() -> None:
    _create_table(
        "hostel",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("owner_user_id", sa.Integer(), sa.ForeignKey("auth_user.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_hostel_owner_user_id", "hostel", ["owner_user_id"], unique=True)

    _create_table(
        "hostel_branch",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("hostel_id", sa.Integer(), sa.ForeignKey("hostel.id"), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("address", sa.String(length=500), nullable=True),
        sa.Column("manager_user_id", sa.Integer(), sa.ForeignKey("auth_user.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("hostel_id", "name", name="uq_hostel_branch_name"),
    )
    op.create_index("ix_hostel_branch_hostel_id", "hostel_branch", ["hostel_id"])
    op.create_index("ix_hostel_branch_manager_user_id", "hostel_branch", ["manager_user_id"], unique=True)

    _create_table(
        "hostel_room",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("branch_id", sa.Integer(), sa.ForeignKey("hostel_branch.id"), nullable=False),
        sa.Column("room_number", sa.String(length=40), nullable=False),
        sa.Column("floor", sa.String(length=40), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("branch_id", "room_number", name="uq_hostel_room_branch_number"),
        sa.UniqueConstraint("id", "branch_id", name="uq_hostel_room_id_branch"),
    )
    op.create_index("ix_hostel_room_branch_id", "hostel_room", ["branch_id"])

    _create_table(
        "hostel_bed",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("room_id", sa.Integer(), nullable=False),
        sa.Column("branch_id", sa.Integer(), sa.ForeignKey("hostel_branch.id"), nullable=False),
        sa.Column("label", sa.String(length=40), nullable=False),
        sa.Column("student_user_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["room_id", "branch_id"],
            ["hostel_room.id", "hostel_room.branch_id"],
            name="fk_hostel_bed_room_branch",
        ),
        sa.UniqueConstraint("room_id", "label", name="uq_hostel_bed_room_label"),
    )
    op.create_index("ix_hostel_bed_room_id", "hostel_bed", ["room_id"])
    op.create_index("ix_hostel_bed_branch_id", "hostel_bed", ["branch_id"])
    op.create_index("ix_hostel_bed_student_user_id", "hostel_bed", ["student_user_id"], unique=True)

    _create_table(
        "hostel_student_profile",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("auth_user.id"), primary_key=True),
        sa.Column("branch_id", sa.Integer(), sa.ForeignKey("hostel_branch.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "branch_id", name="uq_hostel_student_branch"),
    )
    op.create_index("ix_hostel_student_profile_branch_id", "hostel_student_profile", ["branch_id"])
    op.create_foreign_key(
        "fk_hostel_bed_student_profile",
        "hostel_bed",
        "hostel_student_profile",
        ["student_user_id", "branch_id"],
        ["user_id", "branch_id"],
    )

    _create_table(
        "hostel_guardian_student",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("guardian_user_id", sa.Integer(), sa.ForeignKey("auth_user.id"), nullable=False),
        sa.Column("student_user_id", sa.Integer(), nullable=False),
        sa.Column("branch_id", sa.Integer(), sa.ForeignKey("hostel_branch.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["student_user_id", "branch_id"],
            ["hostel_student_profile.user_id", "hostel_student_profile.branch_id"],
            name="fk_guardian_student_profile",
        ),
        sa.UniqueConstraint("guardian_user_id", "student_user_id", name="uq_guardian_student_link"),
    )
    op.create_index("ix_hostel_guardian_student_guardian_user_id", "hostel_guardian_student", ["guardian_user_id"])
    op.create_index("ix_hostel_guardian_student_student_user_id", "hostel_guardian_student", ["student_user_id"])
    op.create_index("ix_hostel_guardian_student_branch_id", "hostel_guardian_student", ["branch_id"])

    _create_table(
        "hostel_attendance",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("student_user_id", sa.Integer(), nullable=False),
        sa.Column("branch_id", sa.Integer(), sa.ForeignKey("hostel_branch.id"), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("punctuality", sa.String(length=16), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by_user_id", sa.Integer(), sa.ForeignKey("auth_user.id"), nullable=False),
        sa.Column("updated_by_user_id", sa.Integer(), sa.ForeignKey("auth_user.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["student_user_id", "branch_id"],
            ["hostel_student_profile.user_id", "hostel_student_profile.branch_id"],
            name="fk_attendance_student_profile",
        ),
        sa.CheckConstraint("status IN ('check_in', 'check_out')", name="ck_hostel_attendance_status"),
        sa.CheckConstraint(
            "punctuality IN ('on_time', 'late')",
            name="ck_hostel_attendance_punctuality",
        ),
    )
    op.create_index("ix_hostel_attendance_student_user_id", "hostel_attendance", ["student_user_id"])
    op.create_index("ix_hostel_attendance_branch_id", "hostel_attendance", ["branch_id"])
    op.create_index(
        "ix_hostel_attendance_student_time",
        "hostel_attendance",
        ["student_user_id", "occurred_at", "id"],
    )

    _create_table(
        "hostel_attendance_audit",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("attendance_id", sa.Integer(), sa.ForeignKey("hostel_attendance.id"), nullable=False),
        sa.Column("student_user_id", sa.Integer(), sa.ForeignKey("auth_user.id"), nullable=False),
        sa.Column("branch_id", sa.Integer(), sa.ForeignKey("hostel_branch.id"), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("auth_user.id"), nullable=False),
        sa.Column("action", sa.String(length=16), nullable=False),
        sa.Column("before_state", sa.JSON(), nullable=True),
        sa.Column("after_state", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("action IN ('created', 'updated')", name="ck_hostel_attendance_audit_action"),
    )
    op.create_index("ix_hostel_attendance_audit_attendance_id", "hostel_attendance_audit", ["attendance_id"])
    op.create_index("ix_hostel_attendance_audit_student_user_id", "hostel_attendance_audit", ["student_user_id"])
    op.create_index("ix_hostel_attendance_audit_branch_id", "hostel_attendance_audit", ["branch_id"])

    if op.get_bind().dialect.name == "postgresql":
        _enable_rls()


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        for table, policies in (
            ("hostel_attendance_audit", ("attendance_audit_read", "attendance_audit_create")),
            ("hostel_attendance", ("attendance_read", "attendance_create", "attendance_update")),
            ("hostel_guardian_student", ("guardian_link_read", "guardian_link_manage")),
            ("hostel_student_profile", ("student_profile_read", "student_profile_manage")),
            ("hostel_bed", ("bed_read", "bed_manage")),
            ("hostel_room", ("room_read", "room_manage")),
            ("hostel_branch", ("branch_read", "branch_create", "branch_update", "branch_delete")),
            ("hostel", ("hostel_read", "hostel_create", "hostel_update", "hostel_delete")),
            ("auth_user", ("auth_user_read", "auth_user_create", "auth_user_update", "auth_user_delete")),
        ):
            for policy in policies:
                op.execute(f"DROP POLICY IF EXISTS {policy} ON {table}")
        op.execute("ALTER TABLE auth_user NO FORCE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE auth_user DISABLE ROW LEVEL SECURITY")

    for table in (
        "hostel_attendance_audit",
        "hostel_attendance",
        "hostel_guardian_student",
        "hostel_bed",
        "hostel_student_profile",
        "hostel_room",
        "hostel_branch",
        "hostel",
    ):
        op.drop_table(table)
