import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes.auth import get_current_user
from app.api.routes.hostels import _room_read
from app.api.routes.hostels import router as hostels_router
from app.db.domain_models import Bed, Room, RoomOccupancyStatus
from fastapi_user_auth.auth.models import User, UserRole


@pytest.mark.parametrize(
    ("assigned_beds", "expected_status", "expected_available", "expected_full"),
    [
        (0, RoomOccupancyStatus.EMPTY, 3, False),
        (1, RoomOccupancyStatus.PARTIALLY_OCCUPIED, 2, False),
        (3, RoomOccupancyStatus.FULL, 0, True),
    ],
)
def test_room_occupancy_uses_bed_assignments(
    assigned_beds,
    expected_status,
    expected_available,
    expected_full,
):
    room = Room(id=1, branch_id=2, room_number="101")
    beds = [
        Bed(id=index, room_id=1, branch_id=2, label=str(index), student_user_id=index if index <= assigned_beds else None)
        for index in range(1, 4)
    ]

    result = _room_read(room, beds, include_occupancy=True)

    assert result.capacity == 3
    assert result.occupied_beds == assigned_beds
    assert result.available_beds == expected_available
    assert result.occupancy_status == expected_status
    assert result.is_full is expected_full


def test_room_occupancy_details_are_hidden_from_student_views():
    room = Room(id=1, branch_id=2, room_number="101")
    bed = Bed(id=1, room_id=1, branch_id=2, label="A", student_user_id=8)

    result = _room_read(room, [bed], include_occupancy=False)

    assert result.beds[0].student_user_id == 8
    assert result.capacity is None
    assert result.occupied_beds is None
    assert result.available_beds is None
    assert result.occupancy_status is None
    assert result.is_full is None


def test_zero_bed_room_is_empty_but_not_full():
    room = Room(id=1, branch_id=2, room_number="101")

    result = _room_read(room, [], include_occupancy=True)

    assert result.capacity == 0
    assert result.occupied_beds == 0
    assert result.available_beds == 0
    assert result.occupancy_status == RoomOccupancyStatus.EMPTY
    assert result.is_full is False


def test_student_cannot_manage_beds_or_filter_rooms_by_occupancy():
    app = FastAPI()
    app.include_router(hostels_router)
    student = User(
        username="student",
        password="not-used",
        role=UserRole.STUDENT,
        is_active=True,
    )
    student.id = 8
    app.dependency_overrides[get_current_user] = lambda: student

    with TestClient(app) as client:
        filter_response = client.get("/rooms?occupancy_status=empty")
        create_bed_response = client.post("/rooms/1/beds", json={"label": "A"})
        delete_room_response = client.delete("/rooms/1")
        delete_bed_response = client.delete("/beds/1")
        delete_student_response = client.delete("/students/8")
        staff_response = client.get("/staff")

    assert filter_response.status_code == 403
    assert create_bed_response.status_code == 403
    assert delete_room_response.status_code == 403
    assert delete_bed_response.status_code == 403
    assert delete_student_response.status_code == 403
    assert staff_response.status_code == 403
