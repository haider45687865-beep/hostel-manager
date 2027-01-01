from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, insert
from sqlalchemy.exc import IntegrityError
from sqlmodel import SQLModel

from app.db.domain_models import Branch, Hostel
from fastapi_user_auth.auth.models import User, UserRole


def test_user_role_is_stored_directly_on_user() -> None:
    role = User.__table__.c.role

    assert not role.nullable
    assert not role.foreign_keys
    assert {value.value for value in UserRole} == {
        "super_admin",
        "admin",
        "manager",
        "student",
        "parent_guardian",
    }


def test_user_rejects_unsupported_role() -> None:
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    with engine.begin() as connection:
        with pytest.raises(IntegrityError):
            connection.execute(
                insert(User.__table__).values(
                    create_time=datetime.now(),
                    username="invalid_role",
                    password="secret",
                    role="custom_role",
                    is_active=True,
                )
            )


def test_manager_is_globally_limited_to_one_branch() -> None:
    engine = create_engine("sqlite://")
    tables = [User.__table__, Hostel.__table__, Branch.__table__]
    SQLModel.metadata.create_all(engine, tables=tables)
    now = datetime.now(timezone.utc)

    with engine.begin() as connection:
        connection.execute(
            insert(User.__table__),
            [
                {
                    "create_time": now,
                    "username": "admin",
                    "password": "secret",
                    "role": "admin",
                    "is_active": True,
                },
                {
                    "create_time": now,
                    "username": "manager",
                    "password": "secret",
                    "role": "manager",
                    "is_active": True,
                },
            ],
        )
        connection.execute(
            insert(Hostel.__table__).values(
                name="North Hostel",
                owner_user_id=1,
                created_at=now,
            )
        )
        connection.execute(
            insert(Branch.__table__).values(
                hostel_id=1,
                name="North Branch",
                manager_user_id=2,
                created_at=now,
            )
        )

        with pytest.raises(IntegrityError):
            connection.execute(
                insert(Branch.__table__).values(
                    hostel_id=1,
                    name="South Branch",
                    manager_user_id=2,
                    created_at=now,
                )
            )
