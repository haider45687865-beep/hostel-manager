import os
import secrets
from typing import Dict

import asyncpg
import pytest
from sqlalchemy.engine import make_url

RLS_ADMIN_URL = os.getenv("HOSTEL_RLS_ADMIN_URL")


async def _connect(url: str, user: str = None, password: str = None) -> asyncpg.Connection:
    parsed = make_url(url)
    return await asyncpg.connect(
        host=parsed.host,
        port=parsed.port or 5432,
        database=parsed.database,
        user=user or parsed.username,
        password=password or parsed.password,
    )


async def _scoped_counts(connection: asyncpg.Connection, user_id: int, role: str) -> Dict[str, int]:
    async with connection.transaction():
        await connection.execute("SELECT set_config('app.user_id', $1, true)", str(user_id))
        await connection.execute("SELECT set_config('app.user_role', $1, true)", role)
        return {
            table: await connection.fetchval(f"SELECT count(*) FROM {table}")
            for table in (
                "auth_user",
                "hostel",
                "hostel_branch",
                "hostel_room",
                "hostel_bed",
                "hostel_student_profile",
                "hostel_guardian_student",
                "hostel_attendance",
            )
        }


@pytest.mark.skipif(not RLS_ADMIN_URL, reason="Set HOSTEL_RLS_ADMIN_URL to run PostgreSQL RLS integration tests.")
async def test_postgres_row_security_enforces_tenant_and_user_scopes():
    owner = await _connect(RLS_ADMIN_URL)
    runtime = None
    username = f"rls_{secrets.token_hex(8)}"
    password = secrets.token_urlsafe(24)
    user_ids = []
    hostel_ids = []
    branch_ids = []
    room_ids = []
    bed_ids = []
    student_ids = []
    guardian_link_ids = []
    attendance_ids = []
    role_created = False

    try:
        await owner.execute(
            f'CREATE ROLE "{username}" LOGIN PASSWORD \'{password}\' '
            "NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE"
        )
        role_created = True
        await owner.execute(f'GRANT USAGE ON SCHEMA public TO "{username}"')
        await owner.execute(f'GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO "{username}"')
        await owner.execute(f'GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO "{username}"')

        accounts = (
            ("super_admin", "super_admin"),
            ("admin_a", "admin"),
            ("manager_a", "manager"),
            ("manager_a2", "manager"),
            ("student_a", "student"),
            ("guardian_a", "parent_guardian"),
            ("admin_b", "admin"),
            ("manager_b", "manager"),
            ("student_b", "student"),
            ("student_c", "student"),
        )
        ids = {}
        for label, role in accounts:
            ids[label] = await owner.fetchval(
                "INSERT INTO auth_user (create_time, username, password, is_active, role) "
                "VALUES (now(), $1, 'test-hash', true, $2) RETURNING id",
                f"{username}_{label}",
                role,
            )
            user_ids.append(ids[label])

        for owner_id, name in ((ids["admin_a"], "RLS A"), (ids["admin_b"], "RLS B")):
            hostel_id = await owner.fetchval(
                "INSERT INTO hostel (name, owner_user_id, created_at) VALUES ($1, $2, now()) RETURNING id",
                f"{username}_{name}",
                owner_id,
            )
            hostel_ids.append(hostel_id)

        for hostel_id, manager_id, name in (
            (hostel_ids[0], ids["manager_a"], "Branch A"),
            (hostel_ids[0], ids["manager_a2"], "Branch A2"),
            (hostel_ids[1], ids["manager_b"], "Branch B"),
        ):
            branch_id = await owner.fetchval(
                "INSERT INTO hostel_branch (hostel_id, name, manager_user_id, created_at) "
                "VALUES ($1, $2, $3, now()) RETURNING id",
                hostel_id,
                f"{username}_{name}",
                manager_id,
            )
            branch_ids.append(branch_id)

        for branch_id, student_id in (
            (branch_ids[0], ids["student_a"]),
            (branch_ids[2], ids["student_b"]),
        ):
            student_ids.append(
                await owner.fetchval(
                    "INSERT INTO hostel_student_profile (user_id, branch_id, created_at) "
                    "VALUES ($1, $2, now()) RETURNING user_id",
                    student_id,
                    branch_id,
                )
            )
        student_ids.append(
            await owner.fetchval(
                "INSERT INTO hostel_student_profile (user_id, branch_id, created_at) "
                "VALUES ($1, $2, now()) RETURNING user_id",
                ids["student_c"],
                branch_ids[2],
            )
        )

        guardian_link_ids.append(
            await owner.fetchval(
                "INSERT INTO hostel_guardian_student "
                "(guardian_user_id, student_user_id, branch_id, created_at) "
                "VALUES ($1, $2, $3, now()) RETURNING id",
                ids["guardian_a"],
                ids["student_a"],
                branch_ids[0],
            )
        )

        for branch_id, student_id, room_number in (
            (branch_ids[0], ids["student_a"], "A"),
            (branch_ids[2], ids["student_b"], "B"),
        ):
            room_id = await owner.fetchval(
                "INSERT INTO hostel_room (branch_id, room_number, created_at) "
                "VALUES ($1, $2, now()) RETURNING id",
                branch_id,
                f"{username}_{room_number}",
            )
            room_ids.append(room_id)
            bed_ids.append(
                await owner.fetchval(
                    "INSERT INTO hostel_bed (room_id, branch_id, label, student_user_id) "
                    "VALUES ($1, $2, '1', $3) RETURNING id",
                    room_id,
                    branch_id,
                    student_id,
                )
            )
            attendance_ids.append(
                await owner.fetchval(
                    "INSERT INTO hostel_attendance "
                    "(student_user_id, branch_id, status, punctuality, occurred_at, "
                    "created_by_user_id, updated_by_user_id, created_at, updated_at) "
                    "VALUES ($1, $2, 'check_in', 'on_time', now(), $3, $3, now(), now()) RETURNING id",
                    student_id,
                    branch_id,
                    ids["manager_a"] if room_number == "A" else ids["manager_b"],
                )
            )

        extra_room_id = await owner.fetchval(
            "INSERT INTO hostel_room (branch_id, room_number, created_at) "
            "VALUES ($1, $2, now()) RETURNING id",
            branch_ids[1],
            f"{username}_A2",
        )
        room_ids.append(extra_room_id)
        bed_ids.append(await owner.fetchval(
            "INSERT INTO hostel_bed (room_id, branch_id, label) "
            "VALUES ($1, $2, '1') RETURNING id",
            extra_room_id,
            branch_ids[1],
        ))

        runtime = await _connect(RLS_ADMIN_URL, username, password)
        admin_a = await _scoped_counts(runtime, ids["admin_a"], "admin")
        manager_a = await _scoped_counts(runtime, ids["manager_a"], "manager")
        manager_a2 = await _scoped_counts(runtime, ids["manager_a2"], "manager")
        student_a = await _scoped_counts(runtime, ids["student_a"], "student")
        guardian_a = await _scoped_counts(runtime, ids["guardian_a"], "parent_guardian")
        admin_b = await _scoped_counts(runtime, ids["admin_b"], "admin")
        super_admin = await _scoped_counts(runtime, ids["super_admin"], "super_admin")
        async with runtime.transaction():
            no_context_counts = await runtime.fetchval("SELECT count(*) FROM hostel_attendance")
        async with runtime.transaction():
            await runtime.execute("SELECT set_config('app.user_id', $1, true)", str(ids["admin_a"]))
            await runtime.execute("SELECT set_config('app.user_role', 'admin', true)")
            admin_a_users = {
                row["username"] for row in await runtime.fetch("SELECT username FROM auth_user ORDER BY username")
            }

        assert admin_a["hostel"] == 1 and admin_a["hostel_branch"] == 2
        assert admin_a["auth_user"] == 5
        assert admin_a["hostel_room"] == 2 and admin_a["hostel_bed"] == 2
        assert admin_a["hostel_attendance"] == 1
        assert admin_a["hostel_student_profile"] == 1 and admin_a["hostel_guardian_student"] == 1
        assert manager_a["hostel"] == 0 and manager_a["hostel_branch"] == 1
        assert manager_a["auth_user"] == 3
        assert manager_a["hostel_room"] == 1 and manager_a["hostel_attendance"] == 1
        assert manager_a["hostel_student_profile"] == 1 and manager_a["hostel_guardian_student"] == 1
        assert manager_a2["hostel_branch"] == 1 and manager_a2["hostel_room"] == 1
        assert manager_a2["auth_user"] == 1
        assert manager_a2["hostel_bed"] == 1
        assert manager_a2["hostel_attendance"] == 0
        assert student_a["hostel_branch"] == 0 and student_a["hostel_room"] == 1
        assert student_a["auth_user"] == 1
        assert student_a["hostel_bed"] == 1 and student_a["hostel_attendance"] == 1
        assert student_a["hostel_student_profile"] == 1 and student_a["hostel_guardian_student"] == 0
        assert guardian_a["hostel_room"] == 1 and guardian_a["hostel_attendance"] == 1
        assert guardian_a["auth_user"] == 2
        assert guardian_a["hostel_student_profile"] == 1 and guardian_a["hostel_guardian_student"] == 1
        assert admin_b["hostel_branch"] == 1 and admin_b["hostel_attendance"] == 1
        assert admin_b["auth_user"] == 4
        assert super_admin["hostel"] == 2 and super_admin["hostel_branch"] == 3
        assert super_admin["auth_user"] == len(accounts)
        assert super_admin["hostel_attendance"] == 2
        assert no_context_counts == 0
        assert admin_a_users == {
            f"{username}_admin_a",
            f"{username}_manager_a",
            f"{username}_manager_a2",
            f"{username}_student_a",
            f"{username}_guardian_a",
        }

        with pytest.raises(asyncpg.ForeignKeyViolationError):
            async with runtime.transaction():
                await runtime.execute("SELECT set_config('app.user_id', $1, true)", str(ids["manager_a"]))
                await runtime.execute("SELECT set_config('app.user_role', 'manager', true)")
                await runtime.execute(
                    "INSERT INTO hostel_bed (room_id, branch_id, label, student_user_id) "
                    "VALUES ($1, $2, 'cross-branch', $3)",
                    room_ids[0],
                    branch_ids[0],
                    ids["student_c"],
                )

        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            async with runtime.transaction():
                await runtime.execute("SELECT set_config('app.user_id', $1, true)", str(ids["student_a"]))
                await runtime.execute("SELECT set_config('app.user_role', 'student', true)")
                await runtime.execute(
                    "INSERT INTO hostel_attendance "
                    "(student_user_id, branch_id, status, punctuality, occurred_at, "
                    "created_by_user_id, updated_by_user_id, created_at, updated_at) "
                    "VALUES ($1, $2, 'check_out', NULL, now(), $1, $1, now(), now())",
                    ids["student_a"],
                    branch_ids[0],
                )

        async with runtime.transaction():
            await runtime.execute("SELECT set_config('app.user_id', $1, true)", str(ids["student_a"]))
            await runtime.execute("SELECT set_config('app.user_role', 'student', true)")
            update_result = await runtime.execute(
                "UPDATE hostel_attendance SET status = 'check_out' WHERE id = $1",
                attendance_ids[0],
            )
            assert update_result == "UPDATE 0"

        async with runtime.transaction():
            await runtime.execute("SELECT set_config('app.user_id', $1, true)", str(ids["manager_a"]))
            await runtime.execute("SELECT set_config('app.user_role', 'manager', true)")
            attendance_ids.append(await runtime.fetchval(
                "INSERT INTO hostel_attendance "
                "(student_user_id, branch_id, status, punctuality, occurred_at, "
                "created_by_user_id, updated_by_user_id, created_at, updated_at) "
                "VALUES ($1, $2, 'check_out', NULL, now(), $3, $3, now(), now()) RETURNING id",
                ids["student_a"],
                branch_ids[0],
                ids["manager_a"],
            ))

        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            async with runtime.transaction():
                await runtime.execute("SELECT set_config('app.user_id', $1, true)", str(ids["manager_a"]))
                await runtime.execute("SELECT set_config('app.user_role', 'manager', true)")
                await runtime.execute(
                    "INSERT INTO hostel_attendance "
                    "(student_user_id, branch_id, status, punctuality, occurred_at, "
                    "created_by_user_id, updated_by_user_id, created_at, updated_at) "
                    "VALUES ($1, $2, 'check_out', NULL, now(), $3, $3, now(), now())",
                    ids["student_b"],
                    branch_ids[2],
                    ids["manager_a"],
                )
    finally:
        if runtime is not None:
            await runtime.close()
        if attendance_ids:
            await owner.execute("DELETE FROM hostel_attendance WHERE id = ANY($1::integer[])", attendance_ids)
        if bed_ids:
            await owner.execute("DELETE FROM hostel_bed WHERE id = ANY($1::integer[])", bed_ids)
        if room_ids:
            await owner.execute("DELETE FROM hostel_room WHERE id = ANY($1::integer[])", room_ids)
        if guardian_link_ids:
            await owner.execute("DELETE FROM hostel_guardian_student WHERE id = ANY($1::integer[])", guardian_link_ids)
        if student_ids:
            await owner.execute("DELETE FROM hostel_student_profile WHERE user_id = ANY($1::integer[])", student_ids)
        if branch_ids:
            await owner.execute("DELETE FROM hostel_branch WHERE id = ANY($1::integer[])", branch_ids)
        if hostel_ids:
            await owner.execute("DELETE FROM hostel WHERE id = ANY($1::integer[])", hostel_ids)
        if user_ids:
            await owner.execute("DELETE FROM auth_user WHERE id = ANY($1::integer[])", user_ids)
        if role_created:
            await owner.execute(f'DROP OWNED BY "{username}"')
            await owner.execute(f'DROP ROLE IF EXISTS "{username}"')
        await owner.close()
