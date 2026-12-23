import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes.attendance import router as attendance_router
from app.api.routes.auth import get_current_user
from fastapi_user_auth.auth.models import User, UserRole


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("post", "/attendance/mark", {"student_user_id": 12}),
        ("patch", "/attendance/1", {"occurred_at": "2026-12-23T12:00:00+05:00"}),
    ],
)
def test_student_cannot_mark_or_update_attendance(method, path, payload):
    app = FastAPI()
    app.include_router(attendance_router)
    student = User(
        username="student",
        password="not-used",
        role=UserRole.STUDENT,
        is_active=True,
    )
    student.id = 8
    app.dependency_overrides[get_current_user] = lambda: student

    with TestClient(app) as client:
        response = getattr(client, method)(path, json=payload)

    assert response.status_code == 403
