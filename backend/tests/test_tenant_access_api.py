from datetime import datetime, timezone
from typing import Any

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy_database import AsyncDatabase
from sqlmodel import SQLModel

from app.api.routes import attendance as attendance_routes
from app.api.routes import hostels as hostel_routes
from app.api.routes.auth import get_current_user
from app.db import session as db_session
from app.dependencies import domain_access
from app.services import hostel as hostel_service
from app.db.domain_models import (
    AttendanceAudit,
    AttendancePunctuality,
    AttendanceRecord,
    AttendanceStatus,
    Bed,
    Branch,
    GuardianStudentLink,
    Hostel,
    Room,
    StudentProfile,
)
from app.services import attendance as attendance_service
from fastapi_user_auth.auth.models import User, UserRole


@pytest_asyncio.fixture
async def tenant_api(tmp_path, monkeypatch):
    database = AsyncDatabase.create(f"sqlite+aiosqlite:///{tmp_path}/tenant-access.db")
    await database.async_run_sync(SQLModel.metadata.create_all, is_session=False)

    monkeypatch.setattr(db_session, "database", database)
    monkeypatch.setattr(domain_access, "database", database)
    monkeypatch.setattr(hostel_routes, "database", database)
    monkeypatch.setattr(attendance_service, "database", database)
    monkeypatch.setattr(hostel_service, "database", database)

    now = datetime.now(timezone.utc)
    roles = {
        "super_admin": UserRole.SUPER_ADMIN,
        "admin_a": UserRole.ADMIN,
        "admin_b": UserRole.ADMIN,
        "manager_a1": UserRole.MANAGER,
        "manager_a2": UserRole.MANAGER,
        "manager_b": UserRole.MANAGER,
        "student_a1": UserRole.STUDENT,
        "student_a2": UserRole.STUDENT,
        "student_b": UserRole.STUDENT,
        "guardian_a": UserRole.PARENT_GUARDIAN,
    }
    users = {
        name: User(
            username=name,
            password="unused",
            role=role,
            is_active=True,
            email=f"{name}@example.com",
        )
        for name, role in roles.items()
    }

    async with database.session_maker() as session:
        session.add_all(users.values())
        await session.flush()

        hostel_a = Hostel(name="Hostel A", owner_user_id=users["admin_a"].id)
        hostel_b = Hostel(name="Hostel B", owner_user_id=users["admin_b"].id)
        session.add_all((hostel_a, hostel_b))
        await session.flush()

        branch_a1 = Branch(hostel_id=hostel_a.id, name="A1", manager_user_id=users["manager_a1"].id)
        branch_a2 = Branch(hostel_id=hostel_a.id, name="A2", manager_user_id=users["manager_a2"].id)
        branch_b = Branch(hostel_id=hostel_b.id, name="B", manager_user_id=users["manager_b"].id)
        session.add_all((branch_a1, branch_a2, branch_b))
        await session.flush()

        profiles = [
            StudentProfile(user_id=users["student_a1"].id, branch_id=branch_a1.id),
            StudentProfile(user_id=users["student_a2"].id, branch_id=branch_a1.id),
            StudentProfile(user_id=users["student_b"].id, branch_id=branch_b.id),
        ]
        session.add_all(profiles)
        session.add(
            GuardianStudentLink(
                guardian_user_id=users["guardian_a"].id,
                student_user_id=users["student_a1"].id,
                branch_id=branch_a1.id,
            )
        )

        room_a1 = Room(branch_id=branch_a1.id, room_number="A-101")
        room_a2 = Room(branch_id=branch_a2.id, room_number="A-201")
        room_b = Room(branch_id=branch_b.id, room_number="B-101")
        session.add_all((room_a1, room_a2, room_b))
        await session.flush()

        beds = [
            Bed(room_id=room_a1.id, branch_id=branch_a1.id, label="A", student_user_id=users["student_a1"].id),
            Bed(room_id=room_a1.id, branch_id=branch_a1.id, label="B", student_user_id=users["student_a2"].id),
            Bed(room_id=room_a2.id, branch_id=branch_a2.id, label="A"),
            Bed(room_id=room_b.id, branch_id=branch_b.id, label="A", student_user_id=users["student_b"].id),
        ]
        session.add_all(beds)
        await session.flush()

        records = [
            AttendanceRecord(
                student_user_id=users[student].id,
                branch_id=branch.id,
                status=AttendanceStatus.CHECK_IN,
                punctuality=AttendancePunctuality.ON_TIME,
                occurred_at=now,
                created_by_user_id=users[manager].id,
                updated_by_user_id=users[manager].id,
                created_at=now,
                updated_at=now,
            )
            for student, branch, manager in (
                ("student_a1", branch_a1, "manager_a1"),
                ("student_a2", branch_a1, "manager_a1"),
                ("student_b", branch_b, "manager_b"),
            )
        ]
        session.add_all(records)
        await session.flush()
        session.add_all(
            AttendanceAudit(
                attendance_id=record.id,
                student_user_id=record.student_user_id,
                branch_id=record.branch_id,
                actor_user_id=record.created_by_user_id,
                action="created",
                after_state={"status": "check_in"},
                created_at=now,
            )
            for record in records
        )
        user_ids = {name: user.id for name, user in users.items()}
        ids = {
            "hostel_a": hostel_a.id,
            "hostel_b": hostel_b.id,
            "branch_a1": branch_a1.id,
            "branch_a2": branch_a2.id,
            "branch_b": branch_b.id,
            "room_b": room_b.id,
            "attendance_a1": records[0].id,
            "attendance_b": records[2].id,
        }
        await session.commit()

    actors = {}
    for name, role in roles.items():
        actor = User(username=name, password="unused", role=role, is_active=True)
        actor.id = user_ids[name]
        actors[name] = actor

    app = FastAPI()
    app.add_middleware(database.asgi_middleware)
    app.include_router(hostel_routes.router)
    app.include_router(attendance_routes.router)
    app.dependency_overrides[get_current_user] = lambda: app.state.actor
    app.state.actor = actors["super_admin"]

    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
            yield {"actors": actors, "app": app, "client": client, "ids": ids, "user_ids": user_ids}
    finally:
        await database.async_close()
        await database.engine.dispose()


async def _get_as(api: dict[str, Any], actor_name: str, path: str):
    api["app"].state.actor = api["actors"][actor_name]
    return await api["client"].get(path)


@pytest.mark.asyncio
async def test_admin_lists_only_its_hostel_branches_students_rooms_beds_and_staff(tenant_api):
    api = tenant_api

    hostels = await _get_as(api, "admin_a", "/hostels")
    branches = await _get_as(api, "admin_a", "/branches")
    students = await _get_as(api, "admin_a", "/students")
    rooms = await _get_as(api, "admin_a", "/rooms")
    beds = await _get_as(api, "admin_a", "/beds")
    staff = await _get_as(api, "admin_a", "/staff")

    assert {row["name"] for row in hostels.json()} == {"Hostel A"}
    assert {row["name"] for row in branches.json()} == {"A1", "A2"}
    assert {row["username"] for row in students.json()} == {"student_a1", "student_a2"}
    assert {row["email"] for row in students.json()} == {
        "student_a1@example.com",
        "student_a2@example.com",
    }
    assert {row["room_number"] for row in rooms.json()} == {"A-101", "A-201"}
    assert len(beds.json()) == 3
    assert {row["username"] for row in staff.json()} == {"admin_a", "manager_a1", "manager_a2"}

    foreign_branch_filter = await _get_as(api, "admin_a", f"/branches?hostel_id={api['ids']['hostel_b']}")
    foreign_student_filter = await _get_as(api, "admin_a", f"/students?branch_id={api['ids']['branch_b']}")
    foreign_room_filter = await _get_as(api, "admin_a", f"/rooms?branch_id={api['ids']['branch_b']}")
    foreign_bed_filter = await _get_as(api, "admin_a", f"/beds?branch_id={api['ids']['branch_b']}")
    assert foreign_branch_filter.json() == []
    assert foreign_student_filter.json() == []
    assert foreign_room_filter.json() == []
    assert foreign_bed_filter.json() == []


@pytest.mark.asyncio
async def test_manager_is_limited_to_its_assigned_branch(tenant_api):
    api = tenant_api

    branches = await _get_as(api, "manager_a1", "/branches")
    students = await _get_as(api, "manager_a1", "/students")
    rooms = await _get_as(api, "manager_a1", "/rooms")
    beds = await _get_as(api, "manager_a1", "/beds")
    attendance = await _get_as(api, "manager_a1", "/attendance")
    foreign_branch = await _get_as(api, "manager_a1", f"/branches?hostel_id={api['ids']['hostel_b']}")
    foreign_room = await _get_as(api, "manager_a1", f"/rooms?branch_id={api['ids']['branch_a2']}")
    foreign_attendance = await _get_as(api, "manager_a1", f"/attendance?branch_id={api['ids']['branch_b']}")

    assert {row["name"] for row in branches.json()} == {"A1"}
    assert {row["username"] for row in students.json()} == {"student_a1", "student_a2"}
    assert {row["room_number"] for row in rooms.json()} == {"A-101"}
    assert len(beds.json()) == 2
    assert {row["student_user_id"] for row in attendance.json()} == {
        api["user_ids"]["student_a1"],
        api["user_ids"]["student_a2"],
    }
    assert foreign_branch.json() == []
    assert foreign_room.json() == []
    assert foreign_attendance.status_code == 404


@pytest.mark.asyncio
async def test_student_and_guardian_only_see_their_residents_and_attendance(tenant_api):
    api = tenant_api
    student_id = api["user_ids"]["student_a1"]

    student_list = await _get_as(api, "student_a1", "/students")
    student_beds = await _get_as(api, "student_a1", "/beds")
    student_rooms = await _get_as(api, "student_a1", "/rooms")
    student_attendance = await _get_as(api, "student_a1", "/attendance")
    guardian_list = await _get_as(api, "guardian_a", "/students")
    guardian_beds = await _get_as(api, "guardian_a", "/beds")
    guardian_attendance = await _get_as(api, "guardian_a", "/attendance")
    foreign_room = await _get_as(api, "student_a1", f"/rooms/{api['ids']['room_b']}")

    assert [row["username"] for row in student_list.json()] == ["student_a1"]
    assert student_list.json()[0]["email"] is None
    assert {row["student_user_id"] for row in student_beds.json()} == {student_id}
    student_room = student_rooms.json()[0]
    assert student_room["beds"][0]["student_user_id"] == student_id
    assert student_room["capacity"] is None
    assert {row["student_user_id"] for row in student_attendance.json()} == {student_id}
    assert [row["username"] for row in guardian_list.json()] == ["student_a1"]
    assert guardian_list.json()[0]["email"] is None
    assert {row["student_user_id"] for row in guardian_beds.json()} == {student_id}
    assert {row["student_user_id"] for row in guardian_attendance.json()} == {student_id}
    assert foreign_room.status_code == 404


@pytest.mark.asyncio
async def test_super_admin_sees_all_hostels_branches_staff_residents_and_attendance(tenant_api):
    api = tenant_api

    hostels = await _get_as(api, "super_admin", "/hostels")
    branches = await _get_as(api, "super_admin", "/branches")
    students = await _get_as(api, "super_admin", "/students")
    staff = await _get_as(api, "super_admin", "/staff")
    rooms = await _get_as(api, "super_admin", "/rooms")
    beds = await _get_as(api, "super_admin", "/beds")
    attendance = await _get_as(api, "super_admin", "/attendance")

    assert len(hostels.json()) == 2
    assert len(branches.json()) == 3
    assert len(students.json()) == 3
    assert len(rooms.json()) == 3
    assert len(beds.json()) == 4
    assert len(attendance.json()) == 3
    assert {row["username"] for row in staff.json()} == {
        "admin_a",
        "admin_b",
        "manager_a1",
        "manager_a2",
        "manager_b",
    }


@pytest.mark.asyncio
async def test_admin_cannot_read_other_hostels_attendance_or_audit(tenant_api):
    api = tenant_api
    foreign_student_id = api["user_ids"]["student_b"]

    foreign_attendance = await _get_as(api, "admin_a", f"/attendance?student_user_id={foreign_student_id}")
    own_audit = await _get_as(api, "admin_a", f"/attendance/{api['ids']['attendance_a1']}/audit")
    foreign_audit = await _get_as(api, "admin_a", f"/attendance/{api['ids']['attendance_b']}/audit")

    assert foreign_attendance.json() == []
    assert own_audit.status_code == 200
    assert foreign_audit.status_code == 404


@pytest.mark.asyncio
async def test_admin_and_manager_cannot_mutate_resources_outside_their_scope(tenant_api):
    api = tenant_api
    foreign_student_id = api["user_ids"]["student_b"]
    manager_payload = {"username": "replacement_manager", "password": "valid-password-123"}
    student_payload = {"username": "new_student", "password": "valid-password-123"}

    api["app"].state.actor = api["actors"]["admin_a"]
    branch_create_response = await api["client"].post(
        f"/hostels/{api['ids']['hostel_b']}/branches",
        json={"name": "Unauthorized", "manager": manager_payload},
    )
    manager_update_response = await api["client"].put(
        f"/branches/{api['ids']['branch_b']}/manager",
        json=manager_payload,
    )
    student_update_response = await api["client"].patch(f"/students/{foreign_student_id}", json={"nickname": "Nope"})

    api["app"].state.actor = api["actors"]["manager_a1"]
    other_branch_student_response = await api["client"].post(
        f"/branches/{api['ids']['branch_a2']}/students",
        json=student_payload,
    )

    assert branch_create_response.status_code == 404
    assert manager_update_response.status_code == 404
    assert student_update_response.status_code == 404
    assert other_branch_student_response.status_code == 404
